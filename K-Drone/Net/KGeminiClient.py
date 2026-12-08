import json
import os
import signal
import subprocess
import threading

from System.KDefine import GEMINI_ALLOW_TOOLS, GEMINI_DENY_TOOLS, GEMINI_EMOJI_TIMEOUT_SECONDS, GEMINI_TIMEOUT_SECONDS
from Utils.KPath import get_agy_path, get_gemini_work_path


class KGeminiError(Exception):
    pass


# 구독 계정으로 로그인된 Antigravity CLI(agy)를 실행해 답을 받는다.
class KGeminiClient:

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.process: subprocess.Popen[str] | None = None
        self.stopping = False

    # 답이 올 때까지 기다린다. 한 번에 하나만 부른다.
    def ask(self, prompt: str) -> str:
        return self._ask(prompt, GEMINI_ALLOW_TOOLS, GEMINI_TIMEOUT_SECONDS)

    def ask_emoji(self, prompt: str) -> str:
        return self._ask(prompt, GEMINI_DENY_TOOLS, GEMINI_EMOJI_TIMEOUT_SECONDS)

    def _ask(self, prompt: str, tool_options: list[str], timeout: int) -> str:
        process = self._start(prompt, tool_options)

        try:
            output, error_output = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            raise KGeminiError(f"{timeout}초 안에 답이 오지 않음") from None
        finally:
            self._finish(process)

        return self._parse_answer(process.returncode, output, error_output)

    # 답을 기다리는 중이면 중단시킨다.
    def stop(self) -> None:
        with self.lock:
            self.stopping = True

            if self.process is not None:
                self._kill(self.process)

    def _start(self, prompt: str, tool_options: list[str]) -> subprocess.Popen[str]:
        command = [str(get_agy_path()), *tool_options, "--disable-slash-commands", "--output-format", "json", f"--print={prompt}"]

        with self.lock:
            if self.stopping:
                raise KGeminiError("종료 중")

            try:
                work_path = get_gemini_work_path()
                work_path.mkdir(parents=True, exist_ok=True)
                # start_new_session: agy가 띄운 자식 프로세스까지 한 번에 끝낼 수 있게 한다.
                self.process = subprocess.Popen(
                    command,
                    cwd=work_path,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    encoding="utf-8",
                    errors="replace",
                    start_new_session=True,
                )
            except OSError as error:
                # error를 그대로 쓰면 질문이 섞일 수 있어 원인만 남긴다.
                raise KGeminiError(f"agy 실행 실패: {error.strerror}") from None

            return self.process

    def _finish(self, process: subprocess.Popen[str]) -> None:
        with self.lock:
            self.process = None

            if process.poll() is None:
                self._kill(process)

        # with가 파이프를 닫고 프로세스가 끝나기를 기다린다.
        with process:
            pass

    def _kill(self, process: subprocess.Popen[str]) -> None:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass

    def _parse_answer(self, return_code: int, output: str, error_output: str) -> str:
        try:
            result = json.loads(output)
            status, answer = result["status"], result["response"].strip()
        except (ValueError, KeyError, TypeError, AttributeError):
            raise KGeminiError(f"agy 종료 코드 {return_code}: {error_output.strip()[-300:]}") from None

        if status != "SUCCESS" or not answer:
            raise KGeminiError(f"agy 상태 {status}: {error_output.strip()[-300:]}")

        return str(answer)
