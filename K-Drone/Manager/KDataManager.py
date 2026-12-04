import os
from dataclasses import dataclass

from Manager.KSingleton import KSingleton
from Utils.KLogger import KLOG_ERROR

DEFAULT_NOTIFY_PORT = 8080
MAX_PORT = 65535
# 추측 가능한 짧은 토큰을 막기 위한 최소 길이. (openssl rand -hex 32 권장)
MIN_NOTIFY_TOKEN_LENGTH = 16


@dataclass(frozen=True)
class KConfig:
    slack_bot_token: str  # SLACK_BOT_TOKEN (xoxb-...)
    slack_default_channel: str  # SLACK_DEFAULT_CHANNEL (채널 ID). 비우면 봇이 초대된 모든 채널로 보낸다.
    notify_token: str  # NOTIFY_TOKEN: CI가 Authorization: Bearer 로 보내는 공유 비밀
    notify_port: int  # NOTIFY_PORT (기본 8080)


class KDataManager(KSingleton):
    """설정 등 데이터를 관리한다. 시작할 때 load()를 한 번 부른 뒤 config로 꺼내 쓴다."""

    def __init__(self) -> None:
        self._config: KConfig | None = None

    @property
    def config(self) -> KConfig:
        if self._config is None:
            raise RuntimeError("KDataManager.load()가 성공한 뒤에 config를 사용해야 합니다.")
        return self._config

    def load(self) -> bool:
        """환경 변수에서 설정을 읽는다. 필수 값이 없거나 형식이 틀리면 이유를 로그로 남기고 False."""
        self._config = self._read_environment()
        return self._config is not None

    @staticmethod
    def _read_environment() -> KConfig | None:
        slack_bot_token = os.environ.get("SLACK_BOT_TOKEN", "")
        slack_default_channel = os.environ.get("SLACK_DEFAULT_CHANNEL", "")
        notify_token = os.environ.get("NOTIFY_TOKEN", "")
        port_text = os.environ.get("NOTIFY_PORT", "")

        valid = True
        if not slack_bot_token.startswith("xoxb-"):
            KLOG_ERROR("SLACK_BOT_TOKEN이 없거나 xoxb- 로 시작하지 않습니다.")
            valid = False
        if len(notify_token) < MIN_NOTIFY_TOKEN_LENGTH:
            KLOG_ERROR("NOTIFY_TOKEN이 없거나 %d자보다 짧습니다.", MIN_NOTIFY_TOKEN_LENGTH)
            valid = False

        notify_port = DEFAULT_NOTIFY_PORT
        if port_text:
            if port_text.isascii() and port_text.isdigit() and 1 <= int(port_text) <= MAX_PORT:
                notify_port = int(port_text)
            else:
                KLOG_ERROR("NOTIFY_PORT 값이 올바르지 않습니다: %s", port_text)
                valid = False

        if not valid:
            return None
        return KConfig(slack_bot_token, slack_default_channel, notify_token, notify_port)
