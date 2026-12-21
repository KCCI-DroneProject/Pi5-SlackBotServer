import threading
from datetime import datetime

from Manager.KDataManager import KDataManager, KReminder
from Manager.KEventManager import KEventManager
from Manager.KSingleton import KSingleton
from Manager.KSlackManager import KSlackManager
from System.KDefine import REMINDER_DAYS, REMINDER_STOP_TIMEOUT_SECONDS, REMINDER_SUMMARY_TAG
from System.KEvent import KReminderSummaryEvent
from Utils.KEmoji import KEmoji
from Utils.KLogger import KLOG_ERROR, KLOG_INFO
from Utils.KText import KText

WEEKDAY_NAMES = "월화수목금토일"


class KReminderManager(KSingleton):

    def __init__(self) -> None:
        self.stop_event = threading.Event()
        self.worker = threading.Thread(target=self._run, name="reminder-worker", daemon=True)

    def init(self) -> bool:
        self.worker.start()
        return True

    def deinit(self) -> None:
        self.stop_event.set()

        if self.worker.is_alive():
            self.worker.join(timeout=REMINDER_STOP_TIMEOUT_SECONDS)

    def _run(self) -> None:
        # 보낸 직후에 다시 시작해도 두 번 보내지 않게, 시작한 분은 건너뛴다.
        last_minute = datetime.now().replace(second=0, microsecond=0)

        while not self.stop_event.wait(60 - datetime.now().second):
            minute = datetime.now().replace(second=0, microsecond=0)

            # 조금 일찍 깨어나면 아직 같은 분일 수 있다.
            if minute == last_minute:
                continue

            last_minute = minute

            try:
                self._send_due(minute)
            except Exception:
                KLOG_ERROR("리마인더 전송 실패", exc_info=True)

    def _send_due(self, now: datetime) -> None:
        for reminder in KDataManager.get_instance().get_reminders():
            if reminder.time != f"{now:%H:%M}" or now.weekday() not in REMINDER_DAYS[reminder.days]:
                continue

            self.send(reminder, now)

    # 시간과 상관없이 바로 보낸다.
    def send(self, reminder: KReminder, now: datetime) -> None:
        date = f"{now.month}월 {now.day}일 ({WEEKDAY_NAMES[now.weekday()]})"

        if REMINDER_SUMMARY_TAG in reminder.text:
            KEventManager.get_instance().emit(KReminderSummaryEvent(reminder.channel_id, date, reminder.text))
        else:
            text = KText.get("REMINDER", date=date, text=reminder.text)
            KSlackManager.get_instance().send_message(text, channel=reminder.channel_id, emoji=KEmoji.get_random())

        KLOG_INFO("리마인더 전송: %s %s (%s)", reminder.days, reminder.time, reminder.channel_id)
