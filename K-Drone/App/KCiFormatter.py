from App.KCiEvent import KCiEvent
from Utils.KText import KText

SHORT_COMMIT_LENGTH = 7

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
        details.append(KText.get("CI_COMMIT", commit=event.commit[:SHORT_COMMIT_LENGTH]))

    if details:
        lines.append(" · ".join(details))

    if event.message:
        lines.append(KText.get("CI_MESSAGE", message=event.message))

    if event.url:
        lines.append(KText.get("CI_URL", url=event.url))

    return "\n".join(lines)
