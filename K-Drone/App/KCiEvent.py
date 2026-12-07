import json
from dataclasses import dataclass

EVENT_TYPES = ("build", "test", "deploy", "error")
MAX_FIELD_BYTES = 200
MAX_URL_BYTES = 2000
MAX_MESSAGE_BYTES = 3000
SHORT_COMMIT_LENGTH = 7

ERROR_EMOJI = ":rotating_light:"
DEFAULT_EMOJI = ":information_source:"
STATUS_EMOJIS = {
    "success": ":white_check_mark:",
    "passed": ":white_check_mark:",
    "failure": ":x:",
    "failed": ":x:",
    "started": ":hourglass_flowing_sand:",
    "running": ":hourglass_flowing_sand:",
    "cancelled": ":no_entry_sign:",
    "canceled": ":no_entry_sign:",
    "aborted": ":no_entry_sign:",  # Jenkins ABORTED
    "unstable": ":warning:",  # Jenkins UNSTABLE (테스트 일부 실패 등)
}


class KCiEventError(ValueError):
    """요청 본문이 올바르지 않음. 메시지는 그대로 400 응답 본문이 된다."""


@dataclass(frozen=True)
class KCiEvent:
    """CI 파이프라인이 POST /notify 로 보내는 이벤트."""

    event_type: str  # 필수 (JSON 키: type): build | test | deploy | error
    project: str  # 필수
    status: str = ""  # success | failure | started | cancelled 등 (아이콘 선택에 사용)
    branch: str = ""
    commit: str = ""
    url: str = ""  # 파이프라인·로그 링크 (http/https)
    message: str = ""  # 테스트 요약, 오류 내용 등
    channel: str = ""  # 비우면 slack_default_channel 설정, 그것도 없으면 봇이 초대된 모든 채널


def _read_string(data: dict[str, object], key: str, max_bytes: int) -> str:
    """선택 문자열 필드를 읽는다. 없거나 null이면 빈 문자열."""
    value = data.get(key)

    if value is None:
        return ""

    if not isinstance(value, str):
        raise KCiEventError(f"'{key}' must be a string")

    if len(value.encode("utf-8", errors="replace")) > max_bytes:
        raise KCiEventError(f"'{key}' is too long (max {max_bytes} bytes)")

    return value


def parse_ci_event(body: bytes) -> KCiEvent:
    """JSON 본문을 검증해 이벤트로 바꾼다. 실패하면 KCiEventError."""
    try:
        data = json.loads(body)
    except (ValueError, RecursionError):
        raise KCiEventError("body must be a JSON object") from None

    if not isinstance(data, dict):
        raise KCiEventError("body must be a JSON object")

    event = KCiEvent(
        event_type=_read_string(data, "type", MAX_FIELD_BYTES),
        project=_read_string(data, "project", MAX_FIELD_BYTES),
        status=_read_string(data, "status", MAX_FIELD_BYTES),
        branch=_read_string(data, "branch", MAX_FIELD_BYTES),
        commit=_read_string(data, "commit", MAX_FIELD_BYTES),
        url=_read_string(data, "url", MAX_URL_BYTES),
        message=_read_string(data, "message", MAX_MESSAGE_BYTES),
        channel=_read_string(data, "channel", MAX_FIELD_BYTES),
    )

    if event.event_type not in EVENT_TYPES:
        raise KCiEventError("'type' must be one of build, test, deploy, error")

    if not event.project:
        raise KCiEventError("'project' is required")

    # URL은 <url|label> 링크 문법 안에 들어가므로 구분 문자가 섞이면 거부한다.
    if event.url:
        url_scheme_valid = event.url.startswith(("http://", "https://"))

        if not url_scheme_valid or any(character in event.url for character in "<>| \n"):
            raise KCiEventError("'url' must be an http(s) URL without <, >, | or spaces")

    return event


def _escape_mrkdwn(text: str) -> str:
    """Slack mrkdwn 제어 문자(&, <, >)를 이스케이프한다. 입력이 @channel 멘션이나 링크로 해석되지 않게 한다."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def format_slack_text(event: KCiEvent) -> str:
    """Slack mrkdwn 형식의 메시지 본문을 만든다. 사용자 입력은 이스케이프된다."""

    if event.event_type == "error":
        emoji = ERROR_EMOJI
    else:
        emoji = STATUS_EMOJIS.get(event.status, DEFAULT_EMOJI)

    lines = [f"{emoji} *[{event.event_type}] {_escape_mrkdwn(event.project)}*"]

    if event.status:
        lines[0] += f" — {_escape_mrkdwn(event.status)}"

    details = []

    if event.branch:
        details.append(f"브랜치 `{_escape_mrkdwn(event.branch)}`")

    if event.commit:
        details.append(f"커밋 `{_escape_mrkdwn(event.commit[:SHORT_COMMIT_LENGTH])}`")

    if details:
        lines.append(" · ".join(details))

    if event.message:
        lines.append(_escape_mrkdwn(event.message))

    if event.url:
        lines.append(f"<{_escape_mrkdwn(event.url)}|자세히 보기>")

    return "\n".join(lines)
