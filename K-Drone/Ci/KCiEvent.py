import json
from dataclasses import dataclass

from System.KDefine import CI_MAX_FIELD_BYTES, CI_MAX_MESSAGE_BYTES, CI_MAX_URL_BYTES

EVENT_TYPES = ("build", "test", "deploy", "error")
FAILURE_STATUSES = ("failure", "failed")


# 메시지는 그대로 400 응답 본문이 된다.
class KCiEventError(ValueError):
    pass


@dataclass(frozen=True)
class KCiEvent:
    event_type: str  # 필수 (JSON 키: type): build | test | deploy | error
    project: str  # 필수. 알림 제목에 보인다.
    status: str = ""  # success | failure | started | cancelled 등 (아이콘 선택에 사용)
    branch: str = ""
    commit: str = ""
    last_success_commit: str = ""  # 마지막으로 성공한 빌드의 커밋. 실패 원인을 찾을 때 그 뒤에 바뀐 내용을 본다.
    repo: str = ""  # GitHub 저장소 주소 (http/https). 있으면 커밋과 오류 위치에 링크를 건다.
    url: str = ""  # 파이프라인·로그 링크 (http/https)
    message: str = ""  # 테스트 요약, 오류 내용 등
    channel: str = ""  # 비우면 slack_default_channel 설정, 그것도 없으면 /gem add로 추가한 채널

    # 오류 내용이 있어야 실패 원인을 찾을 수 있다.
    def has_failure_log(self) -> bool:
        if self.status not in FAILURE_STATUSES:
            return False

        return self.message != ""


def _read_string(data: dict[str, object], key: str, max_bytes: int) -> str:
    value = data.get(key)

    if value is None:
        return ""

    if not isinstance(value, str):
        raise KCiEventError(f"'{key}' must be a string")

    if len(value.encode("utf-8", errors="replace")) > max_bytes:
        raise KCiEventError(f"'{key}' is too long (max {max_bytes} bytes)")

    return value


# URL은 <url|label> 링크 문법 안에 들어가므로 구분 문자가 섞이면 거부한다.
def _read_url(data: dict[str, object], key: str) -> str:
    url = _read_string(data, key, CI_MAX_URL_BYTES)

    if not url:
        return ""

    if not url.startswith(("http://", "https://")) or any(character in url for character in "<>| \n"):
        raise KCiEventError(f"'{key}' must be an http(s) URL without <, >, | or spaces")

    return url


def parse_ci_event(body: bytes) -> KCiEvent:
    try:
        data = json.loads(body)
    except (ValueError, RecursionError):
        raise KCiEventError("body must be a JSON object") from None

    if not isinstance(data, dict):
        raise KCiEventError("body must be a JSON object")

    event = KCiEvent(
        event_type=_read_string(data, "type", CI_MAX_FIELD_BYTES),
        project=_read_string(data, "project", CI_MAX_FIELD_BYTES),
        status=_read_string(data, "status", CI_MAX_FIELD_BYTES),
        branch=_read_string(data, "branch", CI_MAX_FIELD_BYTES),
        commit=_read_string(data, "commit", CI_MAX_FIELD_BYTES),
        last_success_commit=_read_string(data, "last_success_commit", CI_MAX_FIELD_BYTES),
        repo=_read_url(data, "repo"),
        url=_read_url(data, "url"),
        message=_read_string(data, "message", CI_MAX_MESSAGE_BYTES),
        channel=_read_string(data, "channel", CI_MAX_FIELD_BYTES),
    )

    if event.event_type not in EVENT_TYPES:
        raise KCiEventError("'type' must be one of build, test, deploy, error")

    if not event.project:
        raise KCiEventError("'project' is required")

    return event
