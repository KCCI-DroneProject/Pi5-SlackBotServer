import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from Manager.KSingleton import KSingleton
from Utils.KLogger import KLOG_ERROR

# 실행 위치와 상관없이 프로젝트 루트의 Config/config.json을 쓴다.
CONFIG_PATH = Path(__file__).resolve().parents[2] / "Config" / "config.json"
CONFIG_FILE_MODE = 0o600
# 설정 파일이 없을 때 만드는 내용이자, 빠진 항목의 기본값.
DEFAULT_CONFIG: dict[str, Any] = {
    "slack_bot_token": "",
    "slack_default_channel": "",
    "notify_token": "",
    "notify_port": 8080,
}
MAX_PORT = 65535
# 추측 가능한 짧은 토큰을 막기 위한 최소 길이. (openssl rand -hex 32 권장)
MIN_NOTIFY_TOKEN_LENGTH = 16


@dataclass(frozen=True)
class KConfig:
    slack_bot_token: str  # xoxb-...
    slack_default_channel: str  # 채널 ID. 비우면 봇이 초대된 모든 채널로 보낸다.
    notify_token: str  # CI가 Authorization: Bearer 로 보내는 공유 비밀
    notify_port: int


class KDataManager(KSingleton):
    """설정 등 데이터를 관리한다. 시작할 때 init()을 한 번 부른 뒤 config로 꺼내 쓴다."""

    def __init__(self) -> None:
        self._config: KConfig | None = None

    @property
    def config(self) -> KConfig:
        if self._config is None:
            raise RuntimeError("KDataManager.init()이 성공한 뒤에 config를 사용해야 합니다.")
        return self._config

    def init(self) -> bool:
        """config.json을 읽는다. 파일이 없으면 만들고, 값이 틀리면 이유를 로그로 남긴다. 두 경우 모두 False."""
        try:
            text = CONFIG_PATH.read_text(encoding="utf-8")
        except FileNotFoundError:
            self._create_config_file()
            return False
        except (OSError, UnicodeDecodeError) as error:
            KLOG_ERROR("설정 파일 읽기 실패: %s", error)
            return False

        self._config = self._parse_config(text)
        return self._config is not None

    def deinit(self) -> None:
        self._config = None

    @staticmethod
    def _create_config_file() -> None:
        try:
            CONFIG_PATH.parent.mkdir(exist_ok=True)
            # 토큰이 들어갈 파일이므로 처음부터 소유자만 읽고 쓸 수 있게 만든다.
            descriptor = os.open(CONFIG_PATH, os.O_WRONLY | os.O_CREAT | os.O_EXCL, CONFIG_FILE_MODE)
            with open(descriptor, "w", encoding="utf-8") as file:
                json.dump(DEFAULT_CONFIG, file, indent=4)
                file.write("\n")
        except OSError as error:
            KLOG_ERROR("설정 파일 생성 실패: %s", error)
            return
        KLOG_ERROR("설정 파일을 만들었습니다. 값을 채운 뒤 다시 실행하세요: %s", CONFIG_PATH)

    @staticmethod
    def _parse_config(text: str) -> KConfig | None:
        try:
            data = json.loads(text)
        except (ValueError, RecursionError) as error:
            KLOG_ERROR("설정 파일이 올바른 JSON이 아닙니다: %s", error)
            return None
        if not isinstance(data, dict):
            KLOG_ERROR("설정 파일은 JSON 객체여야 합니다.")
            return None

        values = DEFAULT_CONFIG | data
        slack_bot_token = values["slack_bot_token"]
        slack_default_channel = values["slack_default_channel"]
        notify_token = values["notify_token"]
        notify_port = values["notify_port"]

        valid = True
        if not isinstance(slack_bot_token, str) or not slack_bot_token.startswith("xoxb-"):
            KLOG_ERROR("slack_bot_token이 없거나 xoxb- 로 시작하지 않습니다.")
            valid = False
        if not isinstance(slack_default_channel, str):
            KLOG_ERROR("slack_default_channel은 문자열이어야 합니다.")
            valid = False
        if not isinstance(notify_token, str) or len(notify_token) < MIN_NOTIFY_TOKEN_LENGTH:
            KLOG_ERROR("notify_token이 없거나 %d자보다 짧습니다.", MIN_NOTIFY_TOKEN_LENGTH)
            valid = False
        # bool은 int의 하위 타입이라 true가 포트 1로 통과하지 않게 type으로 비교한다.
        if type(notify_port) is not int or not 1 <= notify_port <= MAX_PORT:
            KLOG_ERROR("notify_port는 1~%d 사이의 숫자여야 합니다.", MAX_PORT)
            valid = False

        if not valid:
            return None
        return KConfig(slack_bot_token, slack_default_channel, notify_token, notify_port)
