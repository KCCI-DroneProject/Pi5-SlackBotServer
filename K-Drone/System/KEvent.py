from dataclasses import dataclass


@dataclass(frozen=True)
class KEvent:
    pass


# 봇이 채널에 초대됨
@dataclass(frozen=True)
class KBotJoinedEvent(KEvent):
    channel_id: str


# 봇이 채널에서 빠짐
@dataclass(frozen=True)
class KBotLeftEvent(KEvent):
    channel_id: str


# 봇이 있는 채널에 멤버가 들어옴
@dataclass(frozen=True)
class KMemberJoinedEvent(KEvent):
    channel_id: str
    user_id: str


# 봇이 있는 채널에서 멤버가 나감
@dataclass(frozen=True)
class KMemberLeftEvent(KEvent):
    channel_id: str
    user_id: str
