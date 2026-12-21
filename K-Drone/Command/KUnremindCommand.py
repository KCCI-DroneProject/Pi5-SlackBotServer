from Command.KICommand import KCommandContext, KICommand
from Manager.KDataManager import KDataManager
from System.KDefine import SLACK_COMMAND
from Utils.KText import KText


class KUnremindCommand(KICommand):
    name = "unremind"
    parameter = "<번호>"
    description = "HELP_UNREMIND"

    def execute(self, context: KCommandContext) -> str:
        data_manager = KDataManager.get_instance()
        reminder = data_manager.find_channel_reminder(context.channel_id, context.argument)

        if reminder is None:
            return KText.get("REMINDER_NOT_FOUND", command=SLACK_COMMAND)

        data_manager.remove_reminder(reminder)
        return KText.get("UNREMIND_DONE", days=reminder.days, time=reminder.time, text=reminder.text)
