from datetime import datetime

from Manager.KDataManager import KDataManager, KReminder
from Manager.KReminderManager import KReminderManager
from System.KDefine import MAX_CHANNEL_REMINDERS, REMINDER_DAYS, REMINDER_MAX_LENGTH, SLACK_COMMAND
from Utils.KCmd import K_COMMAND, KCmdContext
from Utils.KText import KText


@K_COMMAND("remind", "<평일|주말|매일> <시:분> <내용>")
def add_reminder(context: KCmdContext) -> str:
    parts = context.argument.split(maxsplit=2)

    if len(parts) < 3 or parts[0] not in REMINDER_DAYS:
        return KText.get("REMIND_USAGE", usage=context.usage)

    days, time_text, text = parts

    try:
        time = f"{datetime.strptime(time_text, '%H:%M'):%H:%M}"
    except ValueError:
        return KText.get("REMIND_USAGE", usage=context.usage)

    if len(text) > REMINDER_MAX_LENGTH:
        return KText.get("REMIND_TOO_LONG", limit=REMINDER_MAX_LENGTH)

    data_manager = KDataManager.get_instance()
    reminder = KReminder(context.channel_id, days, time, text)
    reminders = data_manager.get_channel_reminders(context.channel_id)

    if reminder in reminders:
        return KText.get("REMIND_DUPLICATE")

    if len(reminders) >= MAX_CHANNEL_REMINDERS:
        return KText.get("REMIND_TOO_MANY", limit=MAX_CHANNEL_REMINDERS)

    data_manager.add_reminder(reminder)
    return KText.get("REMIND_DONE", days=days, time=time, text=text)


@K_COMMAND("reminders")
def list_reminders(context: KCmdContext) -> str:
    reminders = KDataManager.get_instance().get_channel_reminders(context.channel_id)

    if not reminders:
        return KText.get("REMINDERS_EMPTY")

    lines = [KText.get("REMINDERS_HEADER")]
    lines.extend(
        KText.get("REMINDERS_ITEM", number=number, days=reminder.days, time=reminder.time, text=reminder.text)
        for number, reminder in enumerate(reminders, start=1)
    )
    return "\n".join(lines)


@K_COMMAND("resend", "<번호>")
def resend_reminder(context: KCmdContext) -> str:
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


@K_COMMAND("unremind", "<번호>")
def remove_reminder(context: KCmdContext) -> str:
    data_manager = KDataManager.get_instance()
    reminder = data_manager.find_channel_reminder(context.channel_id, context.argument)

    if reminder is None:
        return KText.get("REMINDER_NOT_FOUND", command=SLACK_COMMAND)

    data_manager.remove_reminder(reminder)
    return KText.get("UNREMIND_DONE", days=reminder.days, time=reminder.time, text=reminder.text)
