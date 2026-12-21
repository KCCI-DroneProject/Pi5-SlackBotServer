from dataclasses import dataclass, field

from Ci.KCiEvent import KCiEvent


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


# 사용자가 채널에서 봇을 멘션함
@dataclass(frozen=True)
class KMentionEvent(KEvent):
    channel_id: str
    user_id: str
    text: str  # 봇 멘션을 뺀 글자
    thread_ts: str  # 답장을 달 스레드


# CI 알림을 Slack에 보냄
@dataclass(frozen=True)
class KNotifyEvent(KEvent):
    text: str  # Slack에 보낸 글
    channel: str


# 실패한 빌드의 알림을 Slack에 보냄
@dataclass(frozen=True)
class KBuildFailureEvent(KEvent):
    ci_event: KCiEvent


# 지난 작업 요약을 넣어 보낼 리마인더의 시간이 됨
@dataclass(frozen=True)
class KReminderSummaryEvent(KEvent):
    channel_id: str
    date: str  # 글에 보여줄 날짜
    text: str  # REMINDER_SUMMARY_TAG가 들어 있는 글


# 사용자가 Slack에서 커맨드를 입력함
@dataclass(frozen=True)
class KCommandEvent(KEvent):
    channel_id: str
    user_id: str
    text: str  # "/gem" 뒤에 쓴 글자
    response_url: str = field(repr=False)  # 이 주소만 알면 답장을 보낼 수 있으므로 로그에 남기지 않는다.
