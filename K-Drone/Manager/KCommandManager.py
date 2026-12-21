from Command.KAddCommand import KAddCommand
from Command.KHelpCommand import KHelpCommand
from Command.KICommand import KCommandContext, KICommand
from Command.KListCommand import KListCommand
from Command.KRemindCommand import KRemindCommand
from Command.KRemindersCommand import KRemindersCommand
from Command.KRemoveCommand import KRemoveCommand
from Command.KResendCommand import KResendCommand
from Command.KUnremindCommand import KUnremindCommand
from Manager.KEventManager import KEventManager
from Manager.KSingleton import KSingleton
from Manager.KSlackManager import KSlackManager
from System.KDefine import SLACK_COMMAND
from System.KEvent import KCommandEvent
from Utils.KLogger import KLOG_ERROR, KLOG_INFO
from Utils.KText import KText


class KCommandManager(KSingleton):

    def __init__(self) -> None:
        self.commands: dict[str, KICommand] = {}

    def init(self) -> bool:
        self.register(KAddCommand())
        self.register(KRemoveCommand())
        self.register(KListCommand())
        self.register(KRemindCommand())
        self.register(KRemindersCommand())
        self.register(KResendCommand())
        self.register(KUnremindCommand())
        self.register(KHelpCommand(self.commands))

        KEventManager.get_instance().subscribe(KCommandEvent, self.on_command)
        return True

    def deinit(self) -> None:
        self.commands.clear()

    def register(self, command: KICommand) -> None:
        self.commands[command.name] = command

    # 사용자가 Slack에서 커맨드를 입력함
    def on_command(self, event: KCommandEvent) -> None:
        name, _, argument = event.text.strip().partition(" ")
        context = KCommandContext(event.channel_id, event.user_id, argument.strip())
        KSlackManager.get_instance().send_reply(event.response_url, self._execute(name.lower() or KHelpCommand.name, context))

    def _execute(self, name: str, context: KCommandContext) -> str:
        command = self.commands.get(name)

        if command is None:
            return KText.get("COMMAND_UNKNOWN", name=name, command=SLACK_COMMAND)

        KLOG_INFO("커맨드 실행: %s (사용자 %s, 채널 %s)", name, context.user_id, context.channel_id)

        try:
            return command.execute(context)
        except Exception:
            KLOG_ERROR("커맨드 실행 실패: %s", name, exc_info=True)
            return KText.get("COMMAND_FAILED")
