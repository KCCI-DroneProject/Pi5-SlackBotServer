import queue
import threading

from Ci.KCiEvent import KCiEvent
from Manager.KEventManager import KEventManager
from Manager.KSingleton import KSingleton
from Manager.KSlackManager import KSlackManager
from Net.KGeminiClient import KGeminiClient
from Net.KGithubClient import KGithubClient
from System.KDefine import (
    GEMINI_ANALYSIS_REQUEST,
    GEMINI_ANALYSIS_TIMEOUT_SECONDS,
    GEMINI_EMOJI_TIMEOUT_SECONDS,
    GEMINI_MAX_ANSWER_LENGTH,
    GEMINI_MAX_CODE_LENGTH,
    GEMINI_MAX_QUESTION_LENGTH,
    GEMINI_MAX_QUEUE_SIZE,
    GEMINI_MAX_THREAD_LENGTH,
    GEMINI_MENTION_REQUEST,
    GEMINI_NONE_TEXT,
    GEMINI_NOTIFY_REQUEST,
    GEMINI_PROMPT,
    GEMINI_STOP_TIMEOUT_SECONDS,
    GEMINI_SUMMARY_REQUEST,
    GEMINI_UNREADABLE_TEXT,
    REMINDER_SUMMARY_TAG,
)
from System.KError import KGeminiError
from System.KEvent import KBuildFailureEvent, KMentionEvent, KNotifyEvent, KReminderSummaryEvent
from Utils.KEmoji import KEmoji
from Utils.KLogger import KLOG_ERROR, KLOG_INFO
from Utils.KPath import get_prompt_path
from Utils.KText import KText


class KGeminiManager(KSingleton):

    def __init__(self) -> None:
        self.prompt = ""
        self.gemini_client = KGeminiClient()
        self.github_client = KGithubClient()
        self.queue: queue.Queue[KMentionEvent | KNotifyEvent | KBuildFailureEvent | KReminderSummaryEvent] = queue.Queue(GEMINI_MAX_QUEUE_SIZE)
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
        KEventManager.get_instance().subscribe(KNotifyEvent, self.on_notify)
        KEventManager.get_instance().subscribe(KBuildFailureEvent, self.on_build_failure)
        KEventManager.get_instance().subscribe(KReminderSummaryEvent, self.on_reminder_summary)
        return True

    def deinit(self) -> None:
        self.stop_event.set()
        self.gemini_client.stop()

        if self.worker.is_alive():
            self.worker.join(timeout=GEMINI_STOP_TIMEOUT_SECONDS)

    # 사용자가 채널에서 봇을 멘션함. 답에 몇 초씩 걸리므로 큐에 넣고 바로 반환한다.
    def on_mention(self, event: KMentionEvent) -> None:
        if not event.text:
            self._reply_notice(event, "GEMINI_EMPTY")
            return

        if len(event.text) > GEMINI_MAX_QUESTION_LENGTH:
            self._reply_notice(event, "GEMINI_TOO_LONG", limit=GEMINI_MAX_QUESTION_LENGTH)
            return

        try:
            self.queue.put_nowait(event)
        except queue.Full:
            self._reply_notice(event, "GEMINI_BUSY")

    # CI 알림을 Slack에 보냄. 알림이 늦지 않게 글은 먼저 나갔고, 어울리는 이미지를 골라 뒤따라 보낸다.
    def on_notify(self, event: KNotifyEvent) -> None:
        # 밀려 있으면 이미지가 너무 늦고 멘션 답장도 늦어지므로 기다리지 않는다. empty()는 처리 중인 작업을 세지 않는다.
        if self.queue.unfinished_tasks == 0:
            self.queue.put_nowait(event)
        else:
            self._send_emoji(event.channel, KEmoji.get_random())

    # 실패한 빌드의 알림을 Slack에 보냄. 원인은 늦게 알려줘도 쓸모 있으므로 밀려 있어도 기다린다.
    def on_build_failure(self, event: KBuildFailureEvent) -> None:
        try:
            self.queue.put_nowait(event)
        except queue.Full:
            self._send_emoji(event.ci_event.channel, KEmoji.get_random())

    # 지난 작업 요약을 넣어 보낼 리마인더의 시간이 됨
    def on_reminder_summary(self, event: KReminderSummaryEvent) -> None:
        try:
            self.queue.put_nowait(event)
        except queue.Full:
            self._send_reminder(event, KText.get("REMINDER_SUMMARY_FAILED"), KEmoji.get_random())

    def _run(self) -> None:
        while not self.stop_event.is_set():
            try:
                # 종료 신호를 확인할 수 있게 주기적으로 깨어난다.
                event = self.queue.get(timeout=1)
            except queue.Empty:
                continue

            try:
                match event:
                    case KMentionEvent():
                        self._answer(event)

                    case KNotifyEvent():
                        self._send_emoji(event.channel, self._choose_emoji(event))

                    case KBuildFailureEvent():
                        self._analyze_failure(event.ci_event)

                    case KReminderSummaryEvent():
                        self._summarize(event)
            except Exception:
                KLOG_ERROR("제미나이 작업 실패", exc_info=True)
            finally:
                self.queue.task_done()

    def _build_prompt(self, request: str) -> str:
        return GEMINI_PROMPT.format(prompt=self.prompt, emojis=KEmoji.get_catalog(), request=request)

    def _answer(self, event: KMentionEvent) -> None:
        # 스레드 밖에서 부르면 스레드 대화가 없어 누가 보냈는지 알 수 없으므로 이름을 붙인다.
        sender_name = KSlackManager.get_instance().get_user_name(event.user_id)

        request = GEMINI_MENTION_REQUEST.format(thread=self._get_thread_text(event), sender=sender_name, text=event.text)

        try:
            answer = self.gemini_client.ask(self._build_prompt(request))
        except KGeminiError as error:
            KLOG_ERROR("제미나이 응답 실패: %s", error)
            self._reply_notice(event, "GEMINI_FAILED")
            return

        KLOG_INFO("제미나이 응답: %d자", len(answer))

        emoji = KEmoji.parse_name(answer)
        # 이미지 이름만 답하면 보낼 글이 없으므로 이름을 글로 쓴다.
        answer = KEmoji.remove_tag(answer) or emoji

        if len(answer) > GEMINI_MAX_ANSWER_LENGTH:
            answer = f"{answer[:GEMINI_MAX_ANSWER_LENGTH]}…"

        self._reply(event, KText.get("GEMINI_ANSWER", answer=answer), emoji)

    # 요약에 실패해도 리마인더는 보낸다.
    def _summarize(self, event: KReminderSummaryEvent) -> None:
        try:
            answer = self.gemini_client.ask(self._build_prompt(GEMINI_SUMMARY_REQUEST.format(date=event.date)))
        except KGeminiError as error:
            KLOG_ERROR("지난 작업 요약 실패: %s", error)
            self._send_reminder(event, KText.get("REMINDER_SUMMARY_FAILED"), KEmoji.get_random())
            return

        summary = KEmoji.remove_tag(answer)[:GEMINI_MAX_ANSWER_LENGTH]
        self._send_reminder(event, summary, KEmoji.parse_name(answer))

    def _send_reminder(self, event: KReminderSummaryEvent, summary: str, emoji: str) -> None:
        # 요약이 앞 글에 붙지 않게 줄을 나눈다.
        before, _, after = event.text.partition(REMINDER_SUMMARY_TAG)
        text = "\n\n".join(part.strip() for part in (before, summary, after) if part.strip())
        KSlackManager.get_instance().send_message(KText.get("REMINDER", date=event.date, text=text), channel=event.channel_id, emoji=emoji)

    def _get_thread_text(self, event: KMentionEvent) -> str:
        messages = KSlackManager.get_instance().get_thread(event.channel_id, event.thread_ts)

        if messages is None:
            return GEMINI_UNREADABLE_TEXT

        # 스레드 밖에서 부르면 멘션한 글 하나뿐이다.
        if len(messages) <= 1:
            return GEMINI_NONE_TEXT

        # 너무 길면 최근 대화를 남긴다.
        return "\n".join(messages)[-GEMINI_MAX_THREAD_LENGTH:]

    def _choose_emoji(self, event: KNotifyEvent) -> str:
        request = GEMINI_NOTIFY_REQUEST.format(text=event.text)

        try:
            answer = self.gemini_client.ask_without_tools(self._build_prompt(request), GEMINI_EMOJI_TIMEOUT_SECONDS)
        except KGeminiError as error:
            KLOG_ERROR("제미나이 이미지 선택 실패: %s", error)
            return KEmoji.get_random()

        emoji = KEmoji.parse_name(answer)

        if KEmoji.find(emoji) is None:
            return KEmoji.get_random()

        return emoji

    # 로그와 코드에 섞인 지시를 따르지 못하게 도구를 막고, 필요한 코드는 봇이 GitHub에서 읽어 넘긴다.
    def _analyze_failure(self, ci_event: KCiEvent) -> None:
        code = self.github_client.fetch_error_code(ci_event)[:GEMINI_MAX_CODE_LENGTH] or GEMINI_NONE_TEXT
        diff = self.github_client.fetch_diff(ci_event)[:GEMINI_MAX_CODE_LENGTH] or GEMINI_NONE_TEXT
        request = GEMINI_ANALYSIS_REQUEST.format(project=ci_event.project, log=ci_event.message, code=code, diff=diff)

        try:
            answer = self.gemini_client.ask_without_tools(self._build_prompt(request), GEMINI_ANALYSIS_TIMEOUT_SECONDS)
        except KGeminiError as error:
            KLOG_ERROR("빌드 실패 분석 실패: %s", error)
            self._send_emoji(ci_event.channel, KEmoji.get_random())
            return

        text = KText.get("BUILD_ANALYSIS", project=ci_event.project, answer=KEmoji.remove_tag(answer)[:GEMINI_MAX_ANSWER_LENGTH])
        KSlackManager.get_instance().send_message(text, ci_event.channel, emoji=KEmoji.parse_name(answer))

    def _send_emoji(self, channel: str, emoji: str) -> None:
        if emoji:
            KSlackManager.get_instance().send_message("", channel, emoji=emoji)

    # 제미나이 없이 text.csv의 문구와 무작위 이미지로 답한다.
    def _reply_notice(self, event: KMentionEvent, key: str, **values: object) -> None:
        self._reply(event, KText.get(key, **values), KEmoji.get_random())

    def _reply(self, event: KMentionEvent, text: str, emoji: str) -> None:
        KSlackManager.get_instance().send_message(text, channel=event.channel_id, thread_ts=event.thread_ts, emoji=emoji)
