from abc import ABC, abstractmethod
from dataclasses import dataclass

from System.KDefine import SLACK_COMMAND


@dataclass(frozen=True)
class KCommandContext:
    channel_id: str
    user_id: str
    argument: str  # 커맨드 이름 뒤에 쓴 글자. "/gem add K-Drone" → "K-Drone"


class KICommand(ABC):
    name: str  # 소문자
    description: str  # text.csv의 key
    parameter: str = ""  # 도움말에서 이름 뒤에 보여줄 입력값. "<프로젝트>"

    def get_full_usage(self) -> str:
        return f"{SLACK_COMMAND} {self.name} {self.parameter}".rstrip()

    # 반환한 글자(Slack mrkdwn)가 커맨드를 쓴 사람에게만 보이는 답장이 된다.
    @abstractmethod
    def execute(self, context: KCommandContext) -> str:
        pass
