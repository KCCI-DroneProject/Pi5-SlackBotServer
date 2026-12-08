import html
import threading
from typing import Any

from slack_sdk import WebClient
from slack_sdk.socket_mode import SocketModeClient
from slack_sdk.socket_mode.client import BaseSocketModeClient
from slack_sdk.socket_mode.request import SocketModeRequest
from slack_sdk.socket_mode.response import SocketModeResponse

from Manager.KEventManager import KEventManager
from System.KDefine import SLACK_RECONNECT_INTERVAL_SECONDS, SLACK_REQUEST_TIMEOUT_SECONDS
from System.KEvent import KBotJoinedEvent, KBotLeftEvent, KCommandEvent, KMemberJoinedEvent, KMemberLeftEvent, KMentionEvent
from Utils.KLogger import KLOG_INFO, KLOG_ERROR


class KSlackReceiver:

    def __init__(self, app_token: str):
        self.stop_event = threading.Event()
        # concurrency=1: 입장·퇴장 이벤트를 받은 순서대로 처리한다.
        self.socket_client = SocketModeClient(
            app_token=app_token,
            web_client=WebClient(timeout=SLACK_REQUEST_TIMEOUT_SECONDS),
            concurrency=1,
        )
        self.socket_client.message_listeners.append(self._on_message)
        self.socket_client.socket_mode_request_listeners.append(self._on_request)
        # 연결을 기다리느라 서버 시작이 늦어지지 않게 따로 연결한다.
        self.connector = threading.Thread(target=self._connect, name="slack-connector", daemon=True)
        self.connector.start()

    def stop(self) -> None:
        self.stop_event.set()
        self.socket_client.close()

    # 연결된 뒤에 끊기면 slack_sdk가 다시 연결하지만, 첫 연결 실패는 재시도하지 않으므로 직접 반복한다.
    def _connect(self) -> None:
        while not self.stop_event.is_set():
            try:
                self.socket_client.connect()
            except Exception as error:
                # invalid_auth: slack_app_token 확인, 그 외에는 Slack 앱의 Socket Mode가 켜져 있는지 확인
                KLOG_ERROR("Slack 이벤트 연결 실패, %d초 뒤 재시도: %s", SLACK_RECONNECT_INTERVAL_SECONDS, error)
                # 한 번 쓴 주소는 다시 쓸 수 없으므로 다음 시도에서 새로 발급받게 한다.
                self.socket_client.wss_uri = None
                self.stop_event.wait(SLACK_RECONNECT_INTERVAL_SECONDS)
                continue

            # 연결하는 동안 stop()이 불렸으면 방금 연 연결을 닫는다.
            if self.stop_event.is_set():
                self.socket_client.close()

            return

    # connect()는 웹소켓 연결에 실패해도 예외 없이 끝날 수 있어, Slack이 hello를 보낸 때를 연결된 것으로 본다.
    def _on_message(self, client: BaseSocketModeClient, message: dict[str, Any], raw_message: str | None) -> None:
        if message.get("type") == "hello":
            KLOG_INFO("Slack 이벤트 수신 연결됨")

    def _on_request(self, client: BaseSocketModeClient, request: SocketModeRequest) -> None:
        # 응답하지 않으면 Slack이 같은 이벤트를 다시 보내므로 처리하기 전에 먼저 응답한다.
        client.send_socket_mode_response(SocketModeResponse(envelope_id=request.envelope_id))

        match request.type:
            case "events_api":
                event = request.payload.get("event", {})
                authorizations = request.payload.get("authorizations") or [{}]
                self._dispatch_event(event, authorizations[0].get("user_id", ""))

            case "slash_commands":
                KEventManager.get_instance().emit(KCommandEvent(
                    channel_id=request.payload.get("channel_id", ""),
                    user_id=request.payload.get("user_id", ""),
                    text=html.unescape(request.payload.get("text", "")),
                    response_url=request.payload.get("response_url", ""),
                ))

    def _dispatch_event(self, event: dict[str, Any], bot_user_id: str) -> None:
        event_type = event.get("type", "")
        channel_id = event.get("channel", "")
        user_id = event.get("user", "")
        is_bot = user_id == bot_user_id
        event_manager = KEventManager.get_instance()

        match event_type:
            case "member_joined_channel" if is_bot:
                event_manager.emit(KBotJoinedEvent(channel_id))

            case "member_joined_channel":
                event_manager.emit(KMemberJoinedEvent(channel_id, user_id))

            # 봇 자신이 빠진 것은 아래 channel_left·group_left로 처리한다.
            case "member_left_channel" if not is_bot:
                event_manager.emit(KMemberLeftEvent(channel_id, user_id))

            case "channel_left" | "group_left":
                event_manager.emit(KBotLeftEvent(channel_id))

            case "app_mention":
                # Slack은 &, <, >를 이스케이프해서 보내므로 사용자가 쓴 글자로 되돌린다.
                text = html.unescape(event.get("text", "").replace(f"<@{bot_user_id}>", "")).strip()
                # 스레드 밖에서 부르면 thread_ts가 없으므로 그 메시지에 새 스레드를 단다.
                thread_ts = event.get("thread_ts") or event.get("ts", "")
                event_manager.emit(KMentionEvent(channel_id, user_id, text, thread_ts))
