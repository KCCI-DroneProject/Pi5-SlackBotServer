import json
import os
import signal
import subprocess
import tempfile
import threading

from System.KDefine import GEMINI_TIMEOUT_SECONDS
from Utils.KPath import get_agy_path

# agy는 파일을 읽고 명령도 실행하는 에이전트다. Slack에서 온 글로 이 기기를 조작하거나 토큰을 읽지 못하게 모두 막는다.
AGY_SETTINGS = json.dumps({
    "permissions": {
        "allow": [],
        "deny": ["command(*)", "read_file(*)", "write_file(*)", "read_url(*)", "mcp(*)"],
    },
})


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
        # 작업 폴더의 파일이 질문에 섞이지 않게 빈 폴더에서 실행한다.
        with tempfile.TemporaryDirectory(prefix="gemini-") as work_dir:
            process = self._start(prompt, work_dir)

            try:
                output, error_output = process.communicate(timeout=GEMINI_TIMEOUT_SECONDS)
            except subprocess.TimeoutExpired:
                raise KGeminiError(f"{GEMINI_TIMEOUT_SECONDS}초 안에 답이 오지 않음") from None
            finally:
                self._finish(process)

        return self._parse_answer(process.returncode, output, error_output)

    # 답을 기다리는 중이면 중단시킨다.
    def stop(self) -> None:
        with self.lock:
            self.stopping = True

            if self.process is not None:
                self._kill(self.process)

    def _start(self, prompt: str, work_dir: str) -> subprocess.Popen[str]:
        command = [str(get_agy_path()), "--settings", AGY_SETTINGS, "--disable-slash-commands", "--output-format", "json", f"--print={prompt}"]

        with self.lock:
            if self.stopping:
                raise KGeminiError("종료 중")

            try:
                # start_new_session: agy가 띄운 자식 프로세스까지 한 번에 끝낼 수 있게 한다.
                self.process = subprocess.Popen(
                    command,
                    cwd=work_dir,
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
