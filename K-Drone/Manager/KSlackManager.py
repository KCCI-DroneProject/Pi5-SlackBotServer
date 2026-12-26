from slack_sdk.errors import SlackClientError

from Manager.KDataManager import KDataManager
from Manager.KEventManager import KEventManager
from Manager.KSingleton import KSingleton
from Net.KSlackClient import KSlackClient, KSlackMessage, KSlackTarget
from Net.KSlackReceiver import KSlackReceiver
from System.KEvent import KBotJoinedEvent, KBotLeftEvent, KCommandEvent, KMemberJoinedEvent, KMemberLeftEvent, KMentionEvent
from Utils.KCmd import KCmd
from Utils.KEmoji import KEmoji
from Utils.KLogger import KLOG_ERROR, KLOG_INFO, KLOG_WARN


class KSlackManager(KSingleton):

    def __init__(self) -> None:
        self.slack_client: KSlackClient | None = None
        self.slack_receiver: KSlackReceiver | None = None

    def init(self) -> bool:
        config = KDataManager.get_instance().config

        if not config.slack_default_channel:
            KLOG_INFO("기본 채널이 없어 추가한 채널로 보냅니다.")

        self.slack_client = KSlackClient(config.slack_bot_token)

        event_manager = KEventManager.get_instance()
        event_manager.subscribe(KBotJoinedEvent, self.on_bot_joined)
        event_manager.subscribe(KBotLeftEvent, self.on_bot_left)
        event_manager.subscribe(KMemberJoinedEvent, self.on_member_joined)
        event_manager.subscribe(KMemberLeftEvent, self.on_member_left)
        event_manager.subscribe(KMentionEvent, self.on_mention)
        event_manager.subscribe(KCommandEvent, self.on_command)

        if config.slack_app_token:
            self.slack_receiver = KSlackReceiver(config.slack_app_token)
        else:
            KLOG_INFO("slack_app_token이 없어 Slack 이벤트를 받지 않습니다.")

        return True

    def deinit(self) -> None:
        if self.slack_receiver is not None:
            self.slack_receiver.stop()
            self.slack_receiver = None

        if self.slack_client is not None:
            self.slack_client.stop()
            self.slack_client = None

    # 큐에 넣고 바로 반환한다. 보낼 채널은 get_target()으로 정한다.
    # emoji는 글 다음에 올릴 Res/Emoji 이미지 이름이다. text를 비우면 이미지만 보낸다.
    def send_message(self, text: str, channel: str = "", thread_ts: str = "", emoji: str = "") -> bool:
        # 종료 중에 다른 스레드가 deinit()을 불러도 안전하게 한 번만 읽는다.
        slack_client = self.slack_client

        if slack_client is None:
            KLOG_WARN("Slack 전송이 준비되지 않아 메시지를 버렸습니다.")
            return False

        image_path = KEmoji.find(emoji)

        if emoji and image_path is None:
            KLOG_WARN("Res/Emoji에 없는 이미지라 뺐습니다: %s", emoji)

        slack_client.enqueue(KSlackMessage(text, self.get_target(channel), thread_ts, image_path))
        return True

    # 메시지를 보낼 채널. channel → 기본 채널 → /gem add로 추가한 채널 순서로 정한다.
    def get_target(self, channel: str) -> KSlackTarget:
        data_manager = KDataManager.get_instance()
        fixed_channel = channel or data_manager.config.slack_default_channel

        if fixed_channel:
            return KSlackTarget(frozenset({fixed_channel}))

        return KSlackTarget(data_manager.get_channels(), invited_only=True)

    # 스레드의 글을 "이름: 내용"으로 반환한다. 응답이 올 때까지 기다린다. 읽지 못하면 None이다.
    def get_thread(self, channel_id: str, thread_ts: str) -> list[str] | None:
        slack_client = self.slack_client

        if slack_client is None:
            return None

        try:
            return slack_client.fetch_thread(channel_id, thread_ts)
        except (SlackClientError, OSError) as error:
            # missing_scope: channels:history, groups:history 권한 추가 후 앱 재설치 필요
            KLOG_ERROR("Slack 스레드 읽기 실패 (%s): %s", channel_id, error)
            return None

    # Slack 표시 이름. 응답이 올 때까지 기다리고, 알 수 없으면 사용자 ID를 그대로 반환한다.
    def get_user_name(self, user_id: str) -> str:
        slack_client = self.slack_client

        if slack_client is None:
            return user_id

        try:
            return slack_client.get_user_name(user_id)
        except (SlackClientError, OSError) as error:
            KLOG_WARN("Slack 사용자 이름 조회 실패 (%s): %s", user_id, error)
            return user_id

    def send_reply(self, response_url: str, text: str) -> None:
        slack_client = self.slack_client

        if slack_client is None:
            KLOG_WARN("Slack 전송이 준비되지 않아 답장을 버렸습니다.")
            return

        slack_client.post_reply(response_url, text)

    # 봇이 채널에 초대됨
    def on_bot_joined(self, event: KBotJoinedEvent) -> None:
        KLOG_INFO("봇이 채널에 초대됨: %s", event.channel_id)

    # 봇이 채널에서 빠짐
    def on_bot_left(self, event: KBotLeftEvent) -> None:
        KLOG_INFO("봇이 채널에서 빠짐: %s", event.channel_id)

    # 봇이 있는 채널에 멤버가 들어옴
    def on_member_joined(self, event: KMemberJoinedEvent) -> None:
        KLOG_INFO("채널 입장: %s (%s)", event.user_id, event.channel_id)

    # 봇이 있는 채널에서 멤버가 나감
    def on_member_left(self, event: KMemberLeftEvent) -> None:
        KLOG_INFO("채널 퇴장: %s (%s)", event.user_id, event.channel_id)

    # 사용자가 채널에서 봇을 멘션함
    def on_mention(self, event: KMentionEvent) -> None:
        KLOG_INFO("멘션: %s (%s), %d자", event.user_id, event.channel_id, len(event.text))

    # 사용자가 Slack에서 커맨드를 입력함
    def on_command(self, event: KCommandEvent) -> None:
        self.send_reply(event.response_url, KCmd.execute(event.text, event.channel_id, event.user_id))
