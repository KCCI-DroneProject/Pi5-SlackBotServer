import importlib
import pkgutil
from collections.abc import Callable
from dataclasses import dataclass
from typing import ClassVar

import Command
from System.KDefine import SLACK_COMMAND
from Utils.KLogger import KLOG_ERROR, KLOG_INFO
from Utils.KText import KText


@dataclass(frozen=True)
class KCmdContext:
    channel_id: str
    user_id: str
    argument: str  # 커맨드 이름 뒤에 쓴 글자. "/gem unremind 1" → "1"
    usage: str  # 입력 형식. "/gem unremind <번호>"


# 반환한 글자(Slack mrkdwn)가 커맨드를 쓴 사람에게만 보이는 답장이 된다.
KCmdHandler = Callable[[KCmdContext], str]


@dataclass(frozen=True)
class KCmdItem:
    name: str
    parameter: str
    handler: KCmdHandler

    def get_usage(self) -> str:
        return f"{SLACK_COMMAND} {self.name} {self.parameter}".rstrip()

    # 도움말 설명의 text.csv key. "add" → "HELP_ADD"
    def get_help_key(self) -> str:
        return f"HELP_{self.name.upper()}"


class KCmd:
    items: ClassVar[dict[str, KCmdItem]] = {}

    # KApp.init()에서 한 번 부른다. import하면 K_COMMAND가 붙은 함수가 등록된다.
    # 도움말은 파일 이름순, 파일 안에서는 적은 순서로 나온다.
    @staticmethod
    def load() -> None:
        for module in pkgutil.iter_modules(Command.__path__):
            importlib.import_module(f"Command.{module.name}")

    # text는 "/gem" 뒤에 쓴 글자다. 답장할 글자를 반환한다.
    @classmethod
    def execute(cls, text: str, channel_id: str, user_id: str) -> str:
        name, _, argument = text.strip().partition(" ")
        name = name.lower() or "help"
        item = cls.items.get(name)

        if item is None:
            return KText.get("COMMAND_UNKNOWN", name=name, command=SLACK_COMMAND)

        KLOG_INFO("커맨드 실행: %s (사용자 %s, 채널 %s)", name, user_id, channel_id)

        try:
            return item.handler(KCmdContext(channel_id, user_id, argument.strip(), item.get_usage()))
        except Exception:
            KLOG_ERROR("커맨드 실행 실패: %s", name, exc_info=True)
            return KText.get("COMMAND_FAILED")


# 함수 위에 붙이면 커맨드로 등록된다. ESP32 펌웨어의 K_COMMAND와 같은 역할이다.
# name은 소문자로 쓰고, parameter는 도움말에서 이름 뒤에 보여줄 입력값이다. "<번호>"
def K_COMMAND(name: str, parameter: str = "") -> Callable[[KCmdHandler], KCmdHandler]:
    def register(handler: KCmdHandler) -> KCmdHandler:
        KCmd.items[name] = KCmdItem(name, parameter, handler)
        return handler

    return register
