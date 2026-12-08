import json
import threading
from dataclasses import asdict, dataclass
from datetime import datetime

from Manager.KSingleton import KSingleton
from Manager.KSlackManager import KSlackManager
from System.KDefine import REMINDER_DAYS, REMINDER_STOP_TIMEOUT_SECONDS
from Utils.KEmoji import KEmoji
from Utils.KJson import write_json
from Utils.KLogger import KLOG_ERROR, KLOG_INFO
from Utils.KPath import get_reminders_path
from Utils.KText import KText

WEEKDAY_NAMES = "월화수목금토일"


@dataclass(frozen=True)
class KReminder:
    channel_id: str
    days: str  # REMINDER_DAYS의 key
    time: str  # HH:MM
    text: str


class KReminderManager(KSingleton):

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.reminders: list[KReminder] = []
        self.stop_event = threading.Event()
        self.worker = threading.Thread(target=self._run, name="reminder-worker", daemon=True)

    def init(self) -> bool:
        if not self._load():
            return False

        self.worker.start()
        return True

    def deinit(self) -> None:
        self.stop_event.set()

        if self.worker.is_alive():
            self.worker.join(timeout=REMINDER_STOP_TIMEOUT_SECONDS)

    def get_reminders(self, channel_id: str) -> list[KReminder]:
        with self.lock:
            return [reminder for reminder in self.reminders if reminder.channel_id == channel_id]

    # 저장에 실패하면 OSError가 나고 목록은 바뀌지 않는다.
    def add(self, reminder: KReminder) -> None:
        with self.lock:
            self._save([*self.reminders, reminder])

    # 저장에 실패하면 OSError가 나고 목록은 바뀌지 않는다.
    def remove(self, reminder: KReminder) -> None:
        with self.lock:
            self._save([item for item in self.reminders if item != reminder])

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
        with self.lock:
            reminders = list(self.reminders)

        for reminder in reminders:
            if reminder.time != f"{now:%H:%M}" or now.weekday() not in REMINDER_DAYS[reminder.days]:
                continue

            date = f"{now.month}월 {now.day}일 ({WEEKDAY_NAMES[now.weekday()]})"
            text = KText.get("REMINDER", date=date, text=reminder.text)
            KSlackManager.get_instance().send_message(text, channel=reminder.channel_id, emoji=KEmoji.get_random())
            KLOG_INFO("리마인더 전송: %s %s (%s)", reminder.days, reminder.time, reminder.channel_id)

    def _load(self) -> bool:
        try:
            data = json.loads(get_reminders_path().read_text(encoding="utf-8"))
            reminders = [KReminder(**item) for item in data]
        except FileNotFoundError:
            return True
        except (OSError, ValueError, TypeError, RecursionError) as error:
            # 빈 목록으로 시작하면 다음 저장 때 기존 내용이 지워지므로 멈춘다.
            KLOG_ERROR("리마인더 파일 읽기 실패: %s", error)
            return False

        if not all(reminder.days in REMINDER_DAYS for reminder in reminders):
            KLOG_ERROR("리마인더 파일의 요일이 올바르지 않습니다: %s", get_reminders_path())
            return False

        self.reminders = reminders
        return True

    # lock을 잡은 상태에서 부른다.
    def _save(self, reminders: list[KReminder]) -> None:
        write_json(get_reminders_path(), [asdict(reminder) for reminder in reminders])
        self.reminders = reminders
