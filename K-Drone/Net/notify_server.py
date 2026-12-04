import hmac
import logging
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from app.ci_event import KCiEventError, format_slack_text, parse_ci_event
from messenger.slack_client import KSlackClient, KSlackMessage

MAX_BODY_BYTES = 64 * 1024
# 느린(또는 악의적인) 클라이언트가 연결을 붙잡지 못하게 하는 소켓 타임아웃.
CLIENT_TIMEOUT_SECONDS = 5

logger = logging.getLogger(__name__)


class KNotifyServer(ThreadingHTTPServer):
    """CI 파이프라인이 보내는 HTTP 요청을 받는다.

    POST /notify  (Authorization: Bearer <NOTIFY_TOKEN>, JSON 본문) → Slack 전송 큐에 넣고 202
    GET  /health  → 200
    """

    daemon_threads = True

    def __init__(self, port: int, notify_token: str, slack_client: KSlackClient):
        self.expected_authorization = f"Bearer {notify_token}".encode()
        self.slack_client = slack_client
        super().__init__(("0.0.0.0", port), KNotifyRequestHandler)


class KNotifyRequestHandler(BaseHTTPRequestHandler):
    server: KNotifyServer
    timeout = CLIENT_TIMEOUT_SECONDS
    # 응답 헤더에 파이썬 버전을 노출하지 않는다.
    server_version = "Pi5-SlackBot"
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
            logger.warning("인증 실패한 /notify 요청 (%s)", self.client_address[0])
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
        if length > MAX_BODY_BYTES:
            self._respond(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, f"body too large (max {MAX_BODY_BYTES} bytes)")
            return

        body = self.rfile.read(length)
        try:
            event = parse_ci_event(body)
        except KCiEventError as error:
            self._respond(HTTPStatus.BAD_REQUEST, str(error))
            return

        self.server.slack_client.enqueue(KSlackMessage(text=format_slack_text(event), channel=event.channel))
        logger.info("알림 접수: [%s] %s %s", event.event_type, event.project, event.status)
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
        # 기본 접근 로그(stderr)는 끄고 필요한 것만 logger로 남긴다.
        logger.debug(format, *args)
