import threading
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass

from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError
from slack_sdk.http_retry.builtin_handlers import (
    ConnectionErrorRetryHandler,
    RateLimitErrorRetryHandler,
    ServerErrorRetryHandler,
)

from System.KDefine import (
    SLACK_CONVERSATION_PAGE_SIZE,
    SLACK_MAX_QUEUE_SIZE,
    SLACK_MAX_RETRY_COUNT,
    SLACK_REQUEST_TIMEOUT_SECONDS,
    SLACK_STOP_TIMEOUT_SECONDS,
)
from Utils.KLogger import KLOG_WARN, KLOG_ERROR


@dataclass(frozen=True)
class KSlackMessage:
    text: str  # Slack mrkdwn
    channel: str = ""  # 비우면 resolve_channels가 정한다


@dataclass(frozen=True)
class KSlackChannel:
    channel_id: str
    name: str


class KSlackClient:

    def __init__(self, bot_token: str, resolve_channels: Callable[[KSlackMessage], list[str]]):
        self.resolve_channels = resolve_channels
        # 연결 오류·5xx·429(Retry-After 준수) 재시도는 slack_sdk에 맡긴다.
        self.web_client = WebClient(
            token=bot_token,
            timeout=SLACK_REQUEST_TIMEOUT_SECONDS,
            retry_handlers=[
                ConnectionErrorRetryHandler(max_retry_count=SLACK_MAX_RETRY_COUNT),
                ServerErrorRetryHandler(max_retry_count=SLACK_MAX_RETRY_COUNT),
                RateLimitErrorRetryHandler(max_retry_count=SLACK_MAX_RETRY_COUNT),
            ],
        )
        self.queue: deque[KSlackMessage] = deque()
        self.condition = threading.Condition()
        self.stopping = False
        # daemon: 종료 대기 시간을 넘긴 전송이 프로세스 종료를 막지 않게 한다.
        self.worker = threading.Thread(target=self._run, name="slack-sender", daemon=True)
        self.worker.start()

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
            channel_ids = self.resolve_channels(message)
        except SlackApiError as error:
            # missing_scope: channels:read, groups:read 권한 추가 후 앱 재설치 필요
            KLOG_ERROR("Slack 채널 목록 조회 실패: %s", error.response.get("error"))
            return

        if not channel_ids:
            KLOG_WARN("보낼 채널이 없습니다. 채널에서 /invite 로 봇을 초대하세요.")
            return

        # 한 채널이 실패해도 나머지 채널에는 보낸다.
        for channel_id in channel_ids:
            try:
                self.web_client.chat_postMessage(channel=channel_id, text=message.text, unfurl_links=False)
            except SlackApiError as error:
                # not_in_channel: 봇을 채널에 초대해야 함, invalid_auth: 토큰 확인, channel_not_found: 채널 ID 확인
                KLOG_ERROR("Slack API 오류 (%s): %s", channel_id, error.response.get("error"))

    # 봇이 초대된 공개·비공개 채널 목록
    def fetch_channels(self) -> list[KSlackChannel]:
        channels: list[KSlackChannel] = []
        for page in self.web_client.users_conversations(
            types="public_channel,private_channel", exclude_archived=True, limit=SLACK_CONVERSATION_PAGE_SIZE
        ):
            channels.extend(KSlackChannel(channel["id"], channel["name"]) for channel in page["channels"])
        return channels
