from Command.KICommand import KCommandContext, KICommand
from Manager.KDataManager import KDataManager
from Utils.KText import KText


class KRemindersCommand(KICommand):
    name = "reminders"
    description = "HELP_REMINDERS"

    def execute(self, context: KCommandContext) -> str:
        reminders = KDataManager.get_instance().get_channel_reminders(context.channel_id)

        if not reminders:
            return KText.get("REMINDERS_EMPTY")

        lines = [KText.get("REMINDERS_HEADER")]
        lines.extend(
            KText.get("REMINDERS_ITEM", number=number, days=reminder.days, time=reminder.time, text=reminder.text)
            for number, reminder in enumerate(reminders, start=1)
        )
        return "\n".join(lines)
