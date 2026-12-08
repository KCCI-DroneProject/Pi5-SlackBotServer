import queue
import threading

from Manager.KEventManager import KEventManager
from Manager.KSingleton import KSingleton
from Manager.KSlackManager import KSlackManager
from Net.KGeminiClient import KGeminiClient, KGeminiError
from System.KDefine import (
    GEMINI_MAX_ANSWER_LENGTH,
    GEMINI_MAX_QUESTION_LENGTH,
    GEMINI_MAX_QUEUE_SIZE,
    GEMINI_STOP_TIMEOUT_SECONDS,
)
from System.KEvent import KMentionEvent
from Utils.KLogger import KLOG_ERROR, KLOG_INFO
from Utils.KPath import get_prompt_path
from Utils.KText import KText


class KGeminiManager(KSingleton):

    def __init__(self) -> None:
        self.prompt = ""
        self.gemini_client = KGeminiClient()
        self.queue: queue.Queue[KMentionEvent] = queue.Queue(GEMINI_MAX_QUEUE_SIZE)
        self.stop_event = threading.Event()
        # daemon: 종료 대기 시간을 넘긴 답변이 프로세스 종료를 막지 않게 한다.
        self.worker = threading.Thread(target=self._run, name="gemini-worker", daemon=True)

    def init(self) -> bool:
        try:
            self.prompt = get_prompt_path().read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:
            KLOG_ERROR("프롬프트 파일 읽기 실패: %s", error)
            return False

        self.worker.start()
        KEventManager.get_instance().subscribe(KMentionEvent, self.on_mention)
        return True

    def deinit(self) -> None:
        self.stop_event.set()
        self.gemini_client.stop()

        if self.worker.is_alive():
            self.worker.join(timeout=GEMINI_STOP_TIMEOUT_SECONDS)

    # 사용자가 채널에서 봇을 멘션함. 답에 몇 초씩 걸리므로 큐에 넣고 바로 반환한다.
    def on_mention(self, event: KMentionEvent) -> None:
        if not event.text:
            self._reply(event, KText.get("GEMINI_EMPTY"))
            return

        if len(event.text) > GEMINI_MAX_QUESTION_LENGTH:
            self._reply(event, KText.get("GEMINI_TOO_LONG", limit=GEMINI_MAX_QUESTION_LENGTH))
            return

        try:
            self.queue.put_nowait(event)
        except queue.Full:
            self._reply(event, KText.get("GEMINI_BUSY"))

    def _run(self) -> None:
        while not self.stop_event.is_set():
            try:
                # 종료 신호를 확인할 수 있게 주기적으로 깨어난다.
                event = self.queue.get(timeout=1)
            except queue.Empty:
                continue

            try:
                self._reply(event, self._answer(event.text))
            except Exception:
                KLOG_ERROR("제미나이 답장 실패", exc_info=True)

    def _answer(self, question: str) -> str:
        try:
            answer = self.gemini_client.ask(f"{self.prompt}\n## 동료가 보낸 메시지\n{question}")
        except KGeminiError as error:
            KLOG_ERROR("제미나이 응답 실패: %s", error)
            return KText.get("GEMINI_FAILED")

        KLOG_INFO("제미나이 응답: %d자", len(answer))

        if len(answer) > GEMINI_MAX_ANSWER_LENGTH:
            answer = f"{answer[:GEMINI_MAX_ANSWER_LENGTH]}…"

        return KText.get("GEMINI_ANSWER", answer=answer)

    def _reply(self, event: KMentionEvent, text: str) -> None:
        KSlackManager.get_instance().send_message(text, channel=event.channel_id, thread_ts=event.thread_ts)
