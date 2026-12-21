import re
from http.client import HTTPException
from urllib.parse import quote
from urllib.request import urlopen

from Ci.KCiEvent import KCiEvent
from Ci.KCiFormatter import find_error_locations
from System.KDefine import GITHUB_MAX_RESPONSE_BYTES, GITHUB_TIMEOUT_SECONDS
from Utils.KLogger import KLOG_WARN

# 오류가 난 줄의 위아래로 몇 줄까지 보여줄지
CONTEXT_LINE_COUNT = 20
REPO_PATTERN = re.compile(r"https://github\.com/([\w.-]+/[\w.-]+?)(?:\.git)?/?")


# 공개 저장소의 코드를 읽는다. 읽지 못하면 빈 글자를 반환한다.
class KGithubClient:

    # 오류가 난 줄 주변의 코드. 줄마다 줄 번호를 붙인다.
    def fetch_error_code(self, event: KCiEvent) -> str:
        repo_name = self._get_repo_name(event)

        if not repo_name:
            return ""

        line_numbers: dict[str, set[int]] = {}

        for path, line in find_error_locations(event.message):
            line_numbers.setdefault(path, set()).update(range(int(line) - CONTEXT_LINE_COUNT, int(line) + CONTEXT_LINE_COUNT + 1))

        parts: list[str] = []

        for path, numbers in line_numbers.items():
            source = self._fetch(f"https://raw.githubusercontent.com/{repo_name}/{quote(event.commit)}/{quote(path)}")

            if source:
                lines = [f"{number}: {text}" for number, text in enumerate(source.splitlines(), start=1) if number in numbers]
                parts.append("\n".join([f"[{path}]", *lines]))

        return "\n\n".join(parts)

    # 마지막으로 성공한 빌드 이후 바뀐 내용. 성공한 적이 없으면 이번 커밋에서 바뀐 내용이다.
    def fetch_diff(self, event: KCiEvent) -> str:
        repo_name = self._get_repo_name(event)

        if not repo_name:
            return ""

        if not event.last_success_commit:
            return self._fetch(f"https://github.com/{repo_name}/commit/{quote(event.commit)}.diff")

        return self._fetch(f"https://github.com/{repo_name}/compare/{quote(event.last_success_commit)}...{quote(event.commit)}.diff")

    # "조직/저장소". 커밋이 없거나 GitHub 저장소가 아니면 빈 글자다.
    @staticmethod
    def _get_repo_name(event: KCiEvent) -> str:
        match = REPO_PATTERN.fullmatch(event.repo)

        if match is None or not event.commit:
            return ""

        return match[1]

    @staticmethod
    def _fetch(url: str) -> str:
        try:
            with urlopen(url, timeout=GITHUB_TIMEOUT_SECONDS) as response:
                body: bytes = response.read(GITHUB_MAX_RESPONSE_BYTES)
        except (OSError, HTTPException) as error:
            KLOG_WARN("GitHub 읽기 실패 (%s): %s", url, error)
            return ""

        return body.decode("utf-8", errors="replace")
