from Command.KICommand import KCommandContext, KICommand
from Manager.KReminderManager import KReminderManager
from System.KDefine import SLACK_COMMAND
from Utils.KText import KText


class KUnremindCommand(KICommand):
    name = "unremind"
    parameter = "<번호>"
    description = "HELP_UNREMIND"

    def execute(self, context: KCommandContext) -> str:
        reminder_manager = KReminderManager.get_instance()
        reminders = reminder_manager.get_reminders(context.channel_id)
        numbers = {str(number): reminder for number, reminder in enumerate(reminders, start=1)}
        reminder = numbers.get(context.argument)

        if reminder is None:
            return KText.get("UNREMIND_NOT_FOUND", command=SLACK_COMMAND)

        reminder_manager.remove(reminder)
        return KText.get("UNREMIND_DONE", days=reminder.days, time=reminder.time, text=reminder.text)
