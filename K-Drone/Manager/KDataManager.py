import json
import os
from dataclasses import asdict, dataclass

from Manager.KSingleton import KSingleton
from System.KDefine import MAX_PORT, MIN_NOTIFY_TOKEN_LENGTH
from Utils.KLogger import KLOG_ERROR
from Utils.KPath import get_config_path


@dataclass(frozen=True)
class KConfig:
    slack_bot_token: str = ""  # xoxb-...
    slack_app_token: str = ""  # xapp-... 비우면 Slack 이벤트를 받지 않는다.
    slack_default_channel: str = ""  # 채널 ID. 비우면 봇이 초대된 모든 채널로 보낸다.
    notify_token: str = ""  # CI가 Authorization: Bearer 로 보내는 공유 비밀
    notify_port: int = 8080


class KDataManager(KSingleton):

    def __init__(self) -> None:
        self._config: KConfig | None = None

    @property
    def config(self) -> KConfig:
        if self._config is None:
            raise RuntimeError("KDataManager.init()이 성공한 뒤에 config를 사용해야 합니다.")

        return self._config

    def init(self) -> bool:
        try:
            text = get_config_path().read_text(encoding="utf-8")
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
        config_path = get_config_path()
        try:
            config_path.parent.mkdir(exist_ok=True)
            # 토큰이 들어갈 파일이므로 처음부터 소유자만 읽고 쓸 수 있게 만든다.
            descriptor = os.open(config_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with open(descriptor, "w", encoding="utf-8") as file:
                json.dump(asdict(KConfig()), file, indent=4)
                file.write("\n")
        except OSError as error:
            KLOG_ERROR("설정 파일 생성 실패: %s", error)
            return
        KLOG_ERROR("설정 파일을 만들었습니다. 값을 채운 뒤 다시 실행하세요: %s", config_path)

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

        # 파일에 빠진 항목은 KConfig의 기본값을 쓴다.
        values = asdict(KConfig()) | data
        slack_bot_token = values["slack_bot_token"]
        slack_app_token = values["slack_app_token"]
        slack_default_channel = values["slack_default_channel"]
        notify_token = values["notify_token"]
        notify_port = values["notify_port"]

        valid = True

        if not isinstance(slack_bot_token, str) or not slack_bot_token.startswith("xoxb-"):
            KLOG_ERROR("slack_bot_token이 없거나 xoxb- 로 시작하지 않습니다.")
            valid = False

        if not isinstance(slack_app_token, str) or (slack_app_token and not slack_app_token.startswith("xapp-")):
            KLOG_ERROR("slack_app_token은 비우거나 xapp- 로 시작해야 합니다.")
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

        return KConfig(slack_bot_token, slack_app_token, slack_default_channel, notify_token, notify_port)
