import re
from urllib.parse import quote

from Ci.KCiEvent import KCiEvent
from Utils.KText import KText

SHORT_COMMIT_LENGTH = 7
MAX_ERROR_LOCATIONS = 5

# 빌드 로그에서 오류가 난 파일과 줄 번호. 저장소 밖 파일(/usr/include 등)은 절대 경로라 걸리지 않는다.
#   K-Drone/App/Src/KApp.cpp:71:23: error: ...
#   /usr/bin/ld: K-Drone/App/Src/KApp.cpp:71:(.text+0x9): undefined reference to ...
#   CMake Error at CMakeLists.txt:51 (find_package):
ERROR_LOCATION_PATTERN = re.compile(
    r"^(?:CMake Error at |\S*ld: )?([\w.+-][\w./+-]*):(\d+)(?: \(|:.*(?:error:|undefined reference|multiple definition))",
    re.MULTILINE,
)

# Jenkins가 빌드 시작 알림의 message에 넣는 커밋 목록 (• 해시 제목 (작성자))
COMMIT_ITEM_PATTERN = re.compile(r"^• ([0-9a-f]{7,40})(?= )", re.MULTILINE)

# CI가 보낸 status → text.csv의 EMOJI_*, NOTIFY_* key
STATUS_KEYS = {
    "success": "SUCCESS",
    "passed": "SUCCESS",
    "failure": "FAILURE",
    "failed": "FAILURE",
    "started": "STARTED",
    "running": "STARTED",
    "cancelled": "CANCELLED",
    "canceled": "CANCELLED",
    "aborted": "CANCELLED",  # Jenkins ABORTED
    "unstable": "UNSTABLE",  # Jenkins UNSTABLE (테스트 일부 실패 등)
}


def format_ci_event(event: KCiEvent) -> str:
    if event.event_type == "error":
        status_key = "ERROR"
    else:
        status_key = STATUS_KEYS.get(event.status, "DEFAULT")

    title = KText.get("CI_TITLE", emoji=KText.get(f"EMOJI_{status_key}"), type=event.event_type, project=event.project)

    if event.status:
        title += KText.get("CI_STATUS", status=event.status)

    lines = [title, KText.get(f"NOTIFY_{status_key}")]
    details = []

    if event.branch:
        details.append(KText.get("CI_BRANCH", branch=event.branch))

    if event.commit:
        details.append(_format_commit(event))

    if details:
        lines.append(" · ".join(details))

    if event.message:
        lines.extend(_format_error_links(event))
        lines.append(_format_message(event))

    if event.url:
        lines.append(KText.get("CI_URL", url=event.url))

    return "\n".join(lines)


def _format_commit(event: KCiEvent) -> str:
    short_commit = event.commit[:SHORT_COMMIT_LENGTH]

    if not event.repo:
        return KText.get("CI_COMMIT", commit=short_commit)

    return KText.get("CI_COMMIT_LINK", commit=short_commit, url=f"{_get_repo_url(event)}/commit/{quote(event.commit)}")


# KText가 이스케이프한 뒤에 링크를 걸어야 링크의 <, >가 그대로 남는다.
def _format_message(event: KCiEvent) -> str:
    message = KText.get("CI_MESSAGE", message=event.message)

    if not event.repo:
        return message

    commit_url = f"{_get_repo_url(event)}/commit"
    return COMMIT_ITEM_PATTERN.sub(lambda match: KText.get("CI_COMMIT_ITEM", commit=match[1], url=f"{commit_url}/{match[1]}"), message)


# 오류가 난 줄을 빌드한 커밋 기준으로 여는 링크
def _format_error_links(event: KCiEvent) -> list[str]:
    if not event.repo or not event.commit:
        return []

    blob_url = f"{_get_repo_url(event)}/blob/{quote(event.commit)}"

    return [
        KText.get("CI_ERROR_LINK", location=f"{path}:{line}", url=f"{blob_url}/{quote(path)}#L{line}")
        for path, line in find_error_locations(event.message)
    ]


# 오류가 난 (파일 경로, 줄 번호)를 앞에서부터 MAX_ERROR_LOCATIONS개 찾는다.
def find_error_locations(message: str) -> list[tuple[str, str]]:
    # 같은 헤더의 오류가 여러 번 나오므로 순서를 지키며 중복을 뺀다.
    return list(dict.fromkeys(ERROR_LOCATION_PATTERN.findall(message)))[:MAX_ERROR_LOCATIONS]


# Jenkins의 GIT_URL은 .git으로 끝난다.
def _get_repo_url(event: KCiEvent) -> str:
    return event.repo.rstrip("/").removesuffix(".git")
