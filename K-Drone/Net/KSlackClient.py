import html
import re
import threading
from collections import deque
from dataclasses import dataclass
from http import HTTPStatus
from pathlib import Path

from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError, SlackClientError
from slack_sdk.http_retry.builtin_handlers import (
    ConnectionErrorRetryHandler,
    RateLimitErrorRetryHandler,
    ServerErrorRetryHandler,
)
from slack_sdk.webhook import WebhookClient

from System.KDefine import (
    SLACK_CONVERSATION_PAGE_SIZE,
    SLACK_MAX_CONNECTION_RETRY_COUNT,
    SLACK_MAX_QUEUE_SIZE,
    SLACK_MAX_RETRY_COUNT,
    SLACK_MAX_THREAD_MESSAGES,
    SLACK_REQUEST_TIMEOUT_SECONDS,
    SLACK_STOP_TIMEOUT_SECONDS,
)
from Utils.KLogger import KLOG_WARN, KLOG_ERROR


@dataclass(frozen=True)
class KSlackTarget:
    channel_ids: frozenset[str]
    invited_only: bool = False  # 봇이 초대된 채널에만 보낸다.


@dataclass(frozen=True)
class KSlackMessage:
    text: str  # Slack mrkdwn. 비우면 이미지만 보낸다.
    target: KSlackTarget
    thread_ts: str = ""  # 넣으면 그 스레드에 답장
    image_path: Path | None = None  # 글 다음에 올릴 이미지


class KSlackClient:

    def __init__(self, bot_token: str):
        self.web_client = self._create_web_client(bot_token)
        self.queue: deque[KSlackMessage] = deque()
        self.condition = threading.Condition()
        self.stopping = False
        self.user_names: dict[str, str] = {}

        # daemon: 종료 대기 시간을 넘긴 전송이 프로세스 종료를 막지 않게 한다.
        self.worker = threading.Thread(target=self._run, name="slack-sender", daemon=True)
        self.worker.start()

    def _create_web_client(self, bot_token: str) -> WebClient:
        # 연결 오류·5xx·429(Retry-After 준수) 재시도는 slack_sdk에 맡긴다.
        return WebClient(
            token=bot_token,
            timeout=SLACK_REQUEST_TIMEOUT_SECONDS,
            retry_handlers=[
                ConnectionErrorRetryHandler(max_retry_count=SLACK_MAX_CONNECTION_RETRY_COUNT),
                ServerErrorRetryHandler(max_retry_count=SLACK_MAX_RETRY_COUNT),
                RateLimitErrorRetryHandler(max_retry_count=SLACK_MAX_RETRY_COUNT),
            ],
        )

    def enqueue(self, message: KSlackMessage) -> None:
        with self.condition:
            if len(self.queue) >= SLACK_MAX_QUEUE_SIZE:
                self.queue.popleft()
                KLOG_WARN("Slack 전송 큐가 가득 차 가장 오래된 메시지를 버렸습니다.")

            self.queue.append(message)
            self.condition.notify()

    def stop(self) -> None:
        with self.condition:
            self.stopping = True
            self.condition.notify()
        self.worker.join(timeout=SLACK_STOP_TIMEOUT_SECONDS)

    def _run(self) -> None:
        while True:
            with self.condition:
                self.condition.wait_for(lambda: self.stopping or len(self.queue) > 0)

                if self.stopping:
                    if self.queue:
                        KLOG_WARN("종료로 전송하지 못한 Slack 메시지 %d건", len(self.queue))

                    return

                message = self.queue.popleft()
            try:
                self._post(message)
            except Exception:
                KLOG_ERROR("Slack 전송 실패", exc_info=True)

    def _post(self, message: KSlackMessage) -> None:
        try:
            channel_ids = self._resolve_channels(message.target)
        except SlackApiError as error:
            # missing_scope: channels:read, groups:read 권한 추가 후 앱 재설치 필요
            KLOG_ERROR("Slack 채널 목록 조회 실패: %s", error.response.get("error"))
            return

        if not channel_ids:
            KLOG_WARN("보낼 채널이 없습니다. 추가한 채널에 봇이 초대됐는지 확인하세요.")
            return

        if message.text:
            channel_ids = self._post_text(message, channel_ids)

        if message.image_path is not None and channel_ids:
            self._upload_image(message.image_path, channel_ids, message.thread_ts)

    # 보내는 데 성공한 채널을 반환한다.
    def _post_text(self, message: KSlackMessage, channel_ids: list[str]) -> list[str]:
        posted_channel_ids: list[str] = []

        # 한 채널이 실패해도 나머지 채널에는 보낸다.
        for channel_id in channel_ids:
            try:
                self.web_client.chat_postMessage(channel=channel_id, text=message.text, thread_ts=message.thread_ts or None, unfurl_links=False)
                posted_channel_ids.append(channel_id)
            except SlackApiError as error:
                # not_in_channel: 봇을 채널에 초대해야 함, invalid_auth: 토큰 확인, channel_not_found: 채널 ID 확인
                KLOG_ERROR("Slack API 오류 (%s): %s", channel_id, error.response.get("error"))
            except (SlackClientError, OSError) as error:
                KLOG_ERROR("Slack 전송 실패 (%s): %s", channel_id, error)

        return posted_channel_ids

    # 채널이 여러 개여도 Slack에 파일이 하나만 쌓이게 한 번 올려 함께 공유한다.
    def _upload_image(self, image_path: Path, channel_ids: list[str], thread_ts: str) -> None:
        try:
            self.web_client.files_upload_v2(
                file=str(image_path),
                filename=image_path.name,
                title=image_path.stem,
                alt_txt=image_path.stem,
                channels=channel_ids,
                thread_ts=thread_ts or None,
            )
        except SlackApiError as error:
            # missing_scope: files:write 권한 추가 후 앱 재설치 필요
            KLOG_ERROR("Slack 이미지 전송 실패 (%s): %s", image_path.name, error.response.get("error"))
        except (SlackClientError, OSError) as error:
            KLOG_ERROR("Slack 이미지 전송 실패 (%s): %s", image_path.name, error)

    def _resolve_channels(self, target: KSlackTarget) -> list[str]:
        if target.invited_only:
            return [channel_id for channel_id in self._fetch_invited_channels() if channel_id in target.channel_ids]

        return list(target.channel_ids)

    # 커맨드를 쓴 사람에게만 보이는 답장. 봇이 초대되지 않은 채널에서도 된다.
    def post_reply(self, response_url: str, text: str) -> None:
        response = WebhookClient(response_url, timeout=SLACK_REQUEST_TIMEOUT_SECONDS).send(
            text=text, response_type="ephemeral"
        )

        if response.status_code != HTTPStatus.OK:
            KLOG_ERROR("커맨드 답장 실패: HTTP %d", response.status_code)

    # 스레드의 글을 "이름: 내용"으로 오래된 것부터 반환한다. 응답이 올 때까지 기다리고, 실패하면 SlackApiError가 난다.
    def fetch_thread(self, channel_id: str, thread_ts: str) -> list[str]:
        # shortcut: 앞에서부터 한 페이지만 읽음, 스레드가 SLACK_MAX_THREAD_MESSAGES개를 넘으면 페이지를 넘겨야 한다.
        response = self.web_client.conversations_replies(channel=channel_id, ts=thread_ts, limit=SLACK_MAX_THREAD_MESSAGES)
        messages: list[str] = []

        for message in response["messages"]:
            # 이미지만 올린 글은 내용이 없다.
            if message.get("text"):
                text = re.sub(r"<@(\w+)>", lambda match: f"@{self.get_user_name(match[1])}", message["text"])
                messages.append(f"{self.get_user_name(message.get('user', ''))}: {html.unescape(text)}")

        return messages

    # 이름을 알 수 없으면 사용자 ID를 그대로 쓴다.
    def get_user_name(self, user_id: str) -> str:
        if user_id in self.user_names:
            return self.user_names[user_id]

        try:
            user = self.web_client.users_info(user=user_id)["user"]
        except SlackApiError as error:
            # missing_scope: users:read 권한 추가 후 앱 재설치 필요
            KLOG_WARN("Slack 사용자 이름 조회 실패 (%s): %s", user_id, error.response.get("error"))
            return user_id

        name: str = user["profile"].get("display_name") or user.get("real_name") or user_id
        self.user_names[user_id] = name
        return name

    # 봇이 초대된 공개·비공개 채널 ID
    def _fetch_invited_channels(self) -> list[str]:
        channel_ids: list[str] = []
        for page in self.web_client.users_conversations(
            types="public_channel,private_channel", exclude_archived=True, limit=SLACK_CONVERSATION_PAGE_SIZE
        ):
            channel_ids.extend(channel["id"] for channel in page["channels"])
        return channel_ids
