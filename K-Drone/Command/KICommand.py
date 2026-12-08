from abc import ABC, abstractmethod
from dataclasses import dataclass

from System.KDefine import SLACK_COMMAND


@dataclass(frozen=True)
class KCommandContext:
    channel_id: str
    user_id: str


class KICommand(ABC):
    name: str  # 소문자
    description: str  # text.csv의 key

    def get_full_usage(self) -> str:
        return f"{SLACK_COMMAND} {self.name}"

    # 반환한 글자(Slack mrkdwn)가 커맨드를 쓴 사람에게만 보이는 답장이 된다.
    @abstractmethod
    def execute(self, context: KCommandContext) -> str:
        pass
