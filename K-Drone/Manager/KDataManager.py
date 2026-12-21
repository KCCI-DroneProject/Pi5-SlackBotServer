import json
import os
import threading
from dataclasses import asdict, dataclass

from Manager.KSingleton import KSingleton
from System.KDefine import MAX_PORT, MIN_NOTIFY_TOKEN_LENGTH, REMINDER_DAYS
from Utils.KEmoji import KEmoji
from Utils.KJson import write_json
from Utils.KLogger import KLOG_ERROR
from Utils.KPath import get_channels_path, get_config_path, get_reminders_path
from Utils.KText import KText


@dataclass(frozen=True)
class KConfig:
    slack_bot_token: str = ""  # xoxb-...
    slack_app_token: str = ""  # xapp-... 비우면 Slack 이벤트를 받지 않는다.
    slack_default_channel: str = ""  # 채널 ID. 비우면 /gem add로 추가한 채널로 보낸다.
    notify_token: str = ""  # CI가 Authorization: Bearer 로 보내는 공유 비밀
    notify_port: int = 8080


@dataclass(frozen=True)
class KReminder:
    channel_id: str
    days: str  # REMINDER_DAYS의 key
    time: str  # HH:MM
    text: str


class KDataManager(KSingleton):

    def __init__(self) -> None:
        self._config: KConfig | None = None
        self._channels_lock = threading.Lock()
        self._channels: frozenset[str] = frozenset()
        self._reminders_lock = threading.Lock()
        self._reminders: list[KReminder] = []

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

        if self._config is None:
            return False

        if not self._load_channels():
            return False

        if not self._load_reminders():
            return False

        if not KText.load():
            return False

        if not KEmoji.load():
            return False

        return True

    def deinit(self) -> None:
        self._config = None

    # 알림을 받는 채널 ID
    def get_channels(self) -> frozenset[str]:
        with self._channels_lock:
            return self._channels

    # 이미 있으면 False. 저장에 실패하면 OSError가 나고 목록은 바뀌지 않는다.
    def add_channel(self, channel_id: str) -> bool:
        with self._channels_lock:
            if channel_id in self._channels:
                return False

            self._save_channels(self._channels | {channel_id})
            return True

    # 없으면 False. 저장에 실패하면 OSError가 나고 목록은 바뀌지 않는다.
    def remove_channel(self, channel_id: str) -> bool:
        with self._channels_lock:
            if channel_id not in self._channels:
                return False

            self._save_channels(self._channels - {channel_id})
            return True

    def _load_channels(self) -> bool:
        try:
            data = json.loads(get_channels_path().read_text(encoding="utf-8"))
        except FileNotFoundError:
            data = []
        except (OSError, ValueError, RecursionError) as error:
            # 빈 목록으로 시작하면 다음 저장 때 기존 내용이 지워지므로 멈춘다.
            KLOG_ERROR("채널 파일 읽기 실패: %s", error)
            return False

        # 예전 형식({채널 ID: 프로젝트 목록})이면 채널 ID만 쓴다.
        if isinstance(data, dict):
            data = list(data)

        if not isinstance(data, list) or not all(isinstance(channel_id, str) for channel_id in data):
            KLOG_ERROR("채널 파일 형식이 올바르지 않습니다: %s", get_channels_path())
            return False

        with self._channels_lock:
            self._channels = frozenset(data)

        return True

    # _channels_lock을 잡은 상태에서 부른다.
    def _save_channels(self, channels: frozenset[str]) -> None:
        write_json(get_channels_path(), sorted(channels))
        self._channels = channels

    # 모든 채널의 리마인더
    def get_reminders(self) -> list[KReminder]:
        with self._reminders_lock:
            return list(self._reminders)

    def get_channel_reminders(self, channel_id: str) -> list[KReminder]:
        return [reminder for reminder in self.get_reminders() if reminder.channel_id == channel_id]

    # number는 /gem reminders에 보이는 번호다. 없는 번호면 None이다.
    def find_channel_reminder(self, channel_id: str, number: str) -> KReminder | None:
        reminders = self.get_channel_reminders(channel_id)
        return {str(index): reminder for index, reminder in enumerate(reminders, start=1)}.get(number)

    # 저장에 실패하면 OSError가 나고 목록은 바뀌지 않는다.
    def add_reminder(self, reminder: KReminder) -> None:
        with self._reminders_lock:
            self._save_reminders([*self._reminders, reminder])

    # 저장에 실패하면 OSError가 나고 목록은 바뀌지 않는다.
    def remove_reminder(self, reminder: KReminder) -> None:
        with self._reminders_lock:
            self._save_reminders([item for item in self._reminders if item != reminder])

    def _load_reminders(self) -> bool:
        try:
            data = json.loads(get_reminders_path().read_text(encoding="utf-8"))
            reminders = [KReminder(**item) for item in data]
        except FileNotFoundError:
            reminders = []
        except (OSError, ValueError, TypeError, RecursionError) as error:
            # 빈 목록으로 시작하면 다음 저장 때 기존 내용이 지워지므로 멈춘다.
            KLOG_ERROR("리마인더 파일 읽기 실패: %s", error)
            return False

        if not all(reminder.days in REMINDER_DAYS for reminder in reminders):
            KLOG_ERROR("리마인더 파일의 요일이 올바르지 않습니다: %s", get_reminders_path())
            return False

        with self._reminders_lock:
            self._reminders = reminders

        return True

    # _reminders_lock을 잡은 상태에서 부른다.
    def _save_reminders(self, reminders: list[KReminder]) -> None:
        write_json(get_reminders_path(), [asdict(reminder) for reminder in reminders])
        self._reminders = reminders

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
