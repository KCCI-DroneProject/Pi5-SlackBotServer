import json
import os
import threading
from dataclasses import asdict, dataclass

from Manager.KSingleton import KSingleton
from System.KDefine import MAX_PORT, MIN_NOTIFY_TOKEN_LENGTH
from Utils.KEmoji import KEmoji
from Utils.KLogger import KLOG_ERROR
from Utils.KPath import get_channels_path, get_config_path
from Utils.KText import KText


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
        self._channels_lock = threading.Lock()
        # 채널 ID → 받을 프로젝트 목록. 없는 채널은 모든 프로젝트를 받는다.
        self._channel_projects: dict[str, list[str]] = {}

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

        if not KText.load():
            return False

        if not KEmoji.load():
            return False

        return True

    def deinit(self) -> None:
        self._config = None

    def get_channel_projects(self, channel_id: str) -> list[str]:
        with self._channels_lock:
            return list(self._channel_projects.get(channel_id, []))

    # 이미 있으면 False. 저장에 실패하면 OSError가 나고 목록은 바뀌지 않는다.
    def add_channel_project(self, channel_id: str, project: str) -> bool:
        with self._channels_lock:
            projects = self._channel_projects.get(channel_id, [])

            if self._has_project(projects, project):
                return False

            self._save_channels(self._channel_projects | {channel_id: [*projects, project]})
            return True

    # 없으면 False. 저장에 실패하면 OSError가 나고 목록은 바뀌지 않는다.
    def remove_channel_project(self, channel_id: str, project: str) -> bool:
        with self._channels_lock:
            projects = self._channel_projects.get(channel_id, [])

            if not self._has_project(projects, project):
                return False

            channel_projects = dict(self._channel_projects)
            remaining = [item for item in projects if item.casefold() != project.casefold()]

            if remaining:
                channel_projects[channel_id] = remaining
            else:
                del channel_projects[channel_id]

            self._save_channels(channel_projects)
            return True

    # 프로젝트를 골라 받는 채널 중 이 프로젝트를 받지 않는 채널
    def get_excluded_channels(self, project: str) -> frozenset[str]:
        with self._channels_lock:
            return frozenset(
                channel_id
                for channel_id, projects in self._channel_projects.items()
                if not self._has_project(projects, project)
            )

    # 사람이 직접 입력하므로 대소문자는 구분하지 않는다.
    def _has_project(self, projects: list[str], project: str) -> bool:
        return project.casefold() in (item.casefold() for item in projects)

    def _load_channels(self) -> bool:
        try:
            data = json.loads(get_channels_path().read_text(encoding="utf-8"))
        except FileNotFoundError:
            data = {}
        except (OSError, ValueError, RecursionError) as error:
            # 빈 목록으로 시작하면 다음 저장 때 기존 내용이 지워지므로 멈춘다.
            KLOG_ERROR("채널 파일 읽기 실패: %s", error)
            return False

        if not isinstance(data, dict) or not all(
            isinstance(projects, list) and projects and all(isinstance(project, str) for project in projects)
            for projects in data.values()
        ):
            KLOG_ERROR("채널 파일 형식이 올바르지 않습니다: %s", get_channels_path())
            return False

        with self._channels_lock:
            self._channel_projects = data

        return True

    # _channels_lock을 잡은 상태에서 부른다.
    def _save_channels(self, channel_projects: dict[str, list[str]]) -> None:
        # 쓰는 도중에 꺼져도 기존 파일이 깨지지 않게 임시 파일에 쓴 뒤 바꾼다.
        channels_path = get_channels_path()
        temporary_path = channels_path.with_suffix(".tmp")
        with open(temporary_path, "w", encoding="utf-8") as file:
            json.dump(channel_projects, file, indent=4, ensure_ascii=False)
            file.write("\n")
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary_path, channels_path)
        self._channel_projects = channel_projects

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
