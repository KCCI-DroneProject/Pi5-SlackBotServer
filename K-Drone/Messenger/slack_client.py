import logging
import threading
from collections import deque
from dataclasses import dataclass

from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError
from slack_sdk.http_retry.builtin_handlers import (
    ConnectionErrorRetryHandler,
    RateLimitErrorRetryHandler,
    ServerErrorRetryHandler,
)

# Slack 장애가 길어져도 메모리가 계속 늘지 않게 하는 상한. 넘치면 가장 오래된 메시지를 버린다.
MAX_QUEUE_SIZE = 100
MAX_RETRY_COUNT = 2
REQUEST_TIMEOUT_SECONDS = 10
# 종료 시 전송 중인 요청(재시도 대기 포함)을 기다리는 최대 시간.
STOP_TIMEOUT_SECONDS = 15
# users.conversations 한 페이지 크기 (Slack 권장 최대 200)
CONVERSATION_PAGE_SIZE = 200

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class KSlackMessage:
    text: str  # Slack mrkdwn
    channel: str = ""  # 비우면 기본 채널, 기본 채널도 없으면 봇이 초대된 모든 채널


class KSlackClient:
    """Slack Web API(chat.postMessage)로 메시지를 보낸다.

    enqueue는 바로 반환하고 전송은 내부 스레드가 순서대로 처리한다.
    (Slack 속도 제한·네트워크 지연이 CI 요청 수신을 막지 않게 하기 위함)
    """

    def __init__(self, bot_token: str, default_channel: str):
        self.default_channel = default_channel
        if not default_channel:
            logger.info("기본 채널이 없어 봇이 초대된 모든 채널로 보냅니다.")
        # 연결 오류·5xx·429(Retry-After 준수) 재시도는 slack_sdk에 맡긴다.
        self.web_client = WebClient(
            token=bot_token,
            timeout=REQUEST_TIMEOUT_SECONDS,
            retry_handlers=[
                ConnectionErrorRetryHandler(max_retry_count=MAX_RETRY_COUNT),
                ServerErrorRetryHandler(max_retry_count=MAX_RETRY_COUNT),
                RateLimitErrorRetryHandler(max_retry_count=MAX_RETRY_COUNT),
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
            if len(self.queue) >= MAX_QUEUE_SIZE:
                self.queue.popleft()
                logger.warning("Slack 전송 큐가 가득 차 가장 오래된 메시지를 버렸습니다.")
            self.queue.append(message)
            self.condition.notify()

    def stop(self) -> None:
        with self.condition:
            self.stopping = True
            self.condition.notify()
        self.worker.join(timeout=STOP_TIMEOUT_SECONDS)

    def _run(self) -> None:
        while True:
            with self.condition:
                self.condition.wait_for(lambda: self.stopping or len(self.queue) > 0)
                if self.stopping:
                    if self.queue:
                        logger.warning("종료로 전송하지 못한 Slack 메시지 %d건", len(self.queue))
                    return
                message = self.queue.popleft()
            try:
                self._post(message)
            except Exception:
                # 전송 스레드가 죽으면 이후 알림이 모두 멈추므로 어떤 예외든 로그만 남기고 계속한다.
                logger.exception("Slack 전송 실패")

    def _post(self, message: KSlackMessage) -> None:
        try:
            channel_ids = self._resolve_channels(message)
        except SlackApiError as error:
            # missing_scope: channels:read, groups:read 권한 추가 후 앱 재설치 필요
            logger.error("Slack 채널 목록 조회 실패: %s", error.response.get("error"))
            return
        if not channel_ids:
            logger.warning("보낼 채널이 없습니다. 채널에서 /invite 로 봇을 초대하세요.")
            return

        # 한 채널이 실패해도 나머지 채널에는 보낸다.
        for channel_id in channel_ids:
            try:
                self.web_client.chat_postMessage(channel=channel_id, text=message.text, unfurl_links=False)
            except SlackApiError as error:
                # not_in_channel: 봇을 채널에 초대해야 함, invalid_auth: 토큰 확인, channel_not_found: 채널 ID 확인
                logger.error("Slack API 오류 (%s): %s", channel_id, error.response.get("error"))

    def _resolve_channels(self, message: KSlackMessage) -> list[str]:
        if message.channel:
            return [message.channel]
        if self.default_channel:
            return [self.default_channel]
        return self._get_member_channels()

    def _get_member_channels(self) -> list[str]:
        """봇이 초대된 공개·비공개 채널 ID 목록. 초대·추방이 바로 반영되도록 매번 조회한다."""
        channel_ids: list[str] = []
        for page in self.web_client.users_conversations(
            types="public_channel,private_channel", exclude_archived=True, limit=CONVERSATION_PAGE_SIZE
        ):
            channel_ids.extend(channel["id"] for channel in page["channels"])
        return channel_ids
