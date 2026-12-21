from datetime import datetime

from Command.KICommand import KCommandContext, KICommand
from Manager.KDataManager import KDataManager
from Manager.KReminderManager import KReminderManager
from System.KDefine import REMINDER_DAYS, SLACK_COMMAND
from Utils.KText import KText


class KResendCommand(KICommand):
    name = "resend"
    parameter = "<번호>"
    description = "HELP_RESEND"

    def execute(self, context: KCommandContext) -> str:
        reminder = KDataManager.get_instance().find_channel_reminder(context.channel_id, context.argument)

        if reminder is None:
            return KText.get("REMINDER_NOT_FOUND", command=SLACK_COMMAND)

        now = datetime.now()

        if now.weekday() not in REMINDER_DAYS[reminder.days]:
            return KText.get("RESEND_NOT_TODAY", days=reminder.days)

        # 아직 시간이 안 된 것을 올리면 제시간에 또 올라간다.
        if reminder.time > f"{now:%H:%M}":
            return KText.get("RESEND_TOO_EARLY", time=reminder.time)

        KReminderManager.get_instance().send(reminder, now)
        return KText.get("RESEND_DONE", time=reminder.time, text=reminder.text)
