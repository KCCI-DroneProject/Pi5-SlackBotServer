from datetime import datetime

from Command.KICommand import KCommandContext, KICommand
from Manager.KReminderManager import KReminder, KReminderManager
from System.KDefine import MAX_CHANNEL_REMINDERS, REMINDER_DAYS, REMINDER_MAX_LENGTH
from Utils.KText import KText


class KRemindCommand(KICommand):
    name = "remind"
    parameter = "<평일|주말|매일> <시:분> <내용>"
    description = "HELP_REMIND"

    def execute(self, context: KCommandContext) -> str:
        parts = context.argument.split(maxsplit=2)

        if len(parts) < 3 or parts[0] not in REMINDER_DAYS:
            return KText.get("REMIND_USAGE", usage=self.get_full_usage())

        days, time_text, text = parts

        try:
            time = f"{datetime.strptime(time_text, '%H:%M'):%H:%M}"
        except ValueError:
            return KText.get("REMIND_USAGE", usage=self.get_full_usage())

        if len(text) > REMINDER_MAX_LENGTH:
            return KText.get("REMIND_TOO_LONG", limit=REMINDER_MAX_LENGTH)

        reminder_manager = KReminderManager.get_instance()
        reminder = KReminder(context.channel_id, days, time, text)
        reminders = reminder_manager.get_reminders(context.channel_id)

        if reminder in reminders:
            return KText.get("REMIND_DUPLICATE")

        if len(reminders) >= MAX_CHANNEL_REMINDERS:
            return KText.get("REMIND_TOO_MANY", limit=MAX_CHANNEL_REMINDERS)

        reminder_manager.add(reminder)
        return KText.get("REMIND_DONE", days=days, time=time, text=text)
