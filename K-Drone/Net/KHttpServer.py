import hmac
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from Ci.KCiEvent import parse_ci_event
from Ci.KCiFormatter import format_ci_event
from Manager.KEventManager import KEventManager
from Manager.KSlackManager import KSlackManager
from System.KDefine import APP_NAME, HTTP_CLIENT_TIMEOUT_SECONDS, HTTP_MAX_BODY_BYTES
from System.KError import KCiEventError
from System.KEvent import KBuildFailureEvent, KNotifyEvent
from Utils.KLogger import KLOG_DEBUG, KLOG_INFO, KLOG_WARN


class KHttpServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, host: str, port: int, notify_token: str):
        self.expected_authorization = f"Bearer {notify_token}".encode()
        super().__init__((host, port), KHttpRequestHandler)


class KHttpRequestHandler(BaseHTTPRequestHandler):
    server: KHttpServer
    timeout = HTTP_CLIENT_TIMEOUT_SECONDS
    # 응답 헤더에 파이썬 버전을 노출하지 않는다.
    server_version = APP_NAME
    sys_version = ""

    def do_GET(self) -> None:
        path = urlsplit(self.path).path

        if path == "/health":
            self._respond(HTTPStatus.OK, "ok")
        elif path == "/notify":
            self._respond(HTTPStatus.METHOD_NOT_ALLOWED, "use POST")
        else:
            self._respond(HTTPStatus.NOT_FOUND, "not found")

    def do_POST(self) -> None:
        path = urlsplit(self.path).path

        if path == "/health":
            self._respond(HTTPStatus.METHOD_NOT_ALLOWED, "use GET")
            return

        if path != "/notify":
            self._respond(HTTPStatus.NOT_FOUND, "not found")
            return

        # 첫 불일치에서 멈추지 않는 비교로 응답 시간을 통한 토큰 추측을 막는다.
        authorization = self.headers.get("Authorization", "").encode()

        if not hmac.compare_digest(authorization, self.server.expected_authorization):
            KLOG_WARN("인증 실패한 /notify 요청 (%s)", self.client_address[0])
            self._respond(HTTPStatus.UNAUTHORIZED, "unauthorized")
            return

        length_text = self.headers.get("Content-Length")

        if length_text is None:
            self._respond(HTTPStatus.LENGTH_REQUIRED, "Content-Length required")
            return

        if not (length_text.isascii() and length_text.isdigit()):
            self._respond(HTTPStatus.BAD_REQUEST, "invalid Content-Length")
            return

        length = int(length_text)

        if length > HTTP_MAX_BODY_BYTES:
            self._respond(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, f"body too large (max {HTTP_MAX_BODY_BYTES} bytes)")
            return

        body = self.rfile.read(length)
        try:
            event = parse_ci_event(body)
        except KCiEventError as error:
            self._respond(HTTPStatus.BAD_REQUEST, str(error))
            return

        if not KSlackManager.get_instance().get_target(event.channel).channel_ids:
            KLOG_WARN("추가한 채널이 없어 알림을 보내지 않았습니다: %s", event.project)
            self._respond(HTTPStatus.OK, "no channel added")
            return

        text = format_ci_event(event)

        if not KSlackManager.get_instance().send_message(text, event.channel):
            self._respond(HTTPStatus.SERVICE_UNAVAILABLE, "shutting down")
            return

        if event.has_failure_log():
            KEventManager.get_instance().emit(KBuildFailureEvent(event))
        else:
            KEventManager.get_instance().emit(KNotifyEvent(text, event.channel))

        KLOG_INFO("알림 접수: [%s] %s %s", event.event_type, event.project, event.status)
        self._respond(HTTPStatus.ACCEPTED, "queued")

    def _respond(self, status: HTTPStatus, text: str) -> None:
        body = f"{text}\n".encode()
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)
        self.close_connection = True

    def log_message(self, format: str, *args: object) -> None:
        # 기본 접근 로그(stderr)는 끄고 DEBUG 수준으로만 남긴다.
        KLOG_DEBUG(format, *args)
