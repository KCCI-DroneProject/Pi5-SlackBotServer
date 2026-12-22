import json
import re

# 프로그램 정보
APP_NAME = "Pi5-SlackBot"
APP_VERSION = "0.3.0"

# 로그 파일을 날짜별로 보관하는 일수. 지나면 자동으로 지운다.
LOG_KEEP_DAYS = 15

# 설정 검사 기준
MAX_PORT = 65535
# 추측 가능한 짧은 토큰을 막기 위한 최소 길이. (openssl rand -hex 32 권장)
MIN_NOTIFY_TOKEN_LENGTH = 16

# CI 알림 항목별 최대 길이
CI_MAX_FIELD_BYTES = 200
CI_MAX_URL_BYTES = 2000
CI_MAX_MESSAGE_BYTES = 5000

# HTTP 수신
# 모든 네트워크에서 받는다. 127.0.0.1로 열면 다른 기기·Docker 포트 연결로 접속할 수 없다.
HTTP_LISTEN_HOST = "0.0.0.0"
HTTP_MAX_BODY_BYTES = 64 * 1024
# 느린(또는 악의적인) 클라이언트가 연결을 붙잡지 못하게 하는 소켓 타임아웃.
HTTP_CLIENT_TIMEOUT_SECONDS = 5

# Slack 커맨드. 바꾸면 Slack 앱 설정(Slash Commands)에도 같은 이름으로 등록해야 한다.
SLACK_COMMAND = "/gem"

# Slack 전송
# Slack 장애가 길어져도 메모리가 계속 늘지 않게 하는 상한. 넘치면 가장 오래된 메시지를 버린다.
SLACK_MAX_QUEUE_SIZE = 100
SLACK_MAX_RETRY_COUNT = 2
# 인터넷이 잠깐 끊겨도 메시지를 잃지 않게 연결 오류는 더 오래 재시도한다. 간격이 두 배씩 늘어 7번이면 1분 남짓이다.
SLACK_MAX_CONNECTION_RETRY_COUNT = 7
SLACK_REQUEST_TIMEOUT_SECONDS = 10
# 종료 시 전송 중인 요청(재시도 대기 포함)을 기다리는 최대 시간.
SLACK_STOP_TIMEOUT_SECONDS = 15
# 이벤트 수신(Socket Mode) 첫 연결이 실패했을 때 다시 시도하는 간격.
SLACK_RECONNECT_INTERVAL_SECONDS = 30
# users.conversations 한 페이지 크기 (Slack 권장 최대 200)
SLACK_CONVERSATION_PAGE_SIZE = 200
# 멘션받은 스레드에서 읽는 최대 메시지 수
SLACK_MAX_THREAD_MESSAGES = 200

# 리마인더
# 커맨드에 쓰는 요일 이름 → 요일 번호 (월요일 0 ~ 일요일 6)
REMINDER_DAYS = {"평일": range(0, 5), "주말": range(5, 7), "매일": range(0, 7)}
# 리마인더 글에 쓰면 제미나이가 쓴 지난 작업 요약으로 바뀐다.
REMINDER_SUMMARY_TAG = "{요약}"
MAX_CHANNEL_REMINDERS = 20
REMINDER_MAX_LENGTH = 1000
REMINDER_STOP_TIMEOUT_SECONDS = 5

# Res/Emoji에서 이미지로 볼 확장자
EMOJI_EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".webp")
# 제미나이에게 한 번에 보여줄 이미지 수. 전부 보여주면 비슷한 글에 늘 같은 것만 고른다.
EMOJI_CANDIDATE_COUNT = 10
# 제미나이가 답에 적은 이미지 이름. Res/Prompt/GEMINI.md에서 알려준 형식과 같아야 한다.
EMOJI_PATTERN = re.compile(r"\[에모지:([^\]\n]*)\]")

# GitHub에서 코드 읽기
GITHUB_TIMEOUT_SECONDS = 10
GITHUB_MAX_RESPONSE_BYTES = 1024 * 1024

# 제미나이 (agy 실행)
GEMINI_MAX_QUEUE_SIZE = 10
GEMINI_MAX_QUESTION_LENGTH = 4000
# 질문과 함께 넘기는 스레드 대화의 최대 글자 수. 실행 인자 하나는 128KB를 넘을 수 없다.
GEMINI_MAX_THREAD_LENGTH = 20000
# Slack이 권장하는 메시지 한 건의 최대 글자 수
GEMINI_MAX_ANSWER_LENGTH = 4000
# 문서 작성처럼 도구를 여러 번 쓰는 작업까지 기다린다.
GEMINI_TIMEOUT_SECONDS = 300
# 알림에 붙일 이미지를 고르는 시간. 넘으면 무작위로 고른다.
GEMINI_EMOJI_TIMEOUT_SECONDS = 60
# 빌드가 왜 실패했는지 찾는 시간. 넘으면 분석 없이 이미지만 올린다.
GEMINI_ANALYSIS_TIMEOUT_SECONDS = 180
# 빌드 실패를 분석할 때 넘기는 코드와 바뀐 내용 각각의 최대 글자 수
GEMINI_MAX_CODE_LENGTH = 10000
GEMINI_STOP_TIMEOUT_SECONDS = 5
# 제미나이에게 보내는 글의 형식. 제목과 빈 값 표시는 Res/Prompt/GEMINI.md에서 알려준 이름과 같아야 한다.
GEMINI_PROMPT = "{prompt}\n## 에모지 목록\n{emojis}\n\n{request}"
GEMINI_MENTION_REQUEST = "## 스레드 대화\n{thread}\n\n## 동료가 보낸 메시지\n{sender}: {text}"
GEMINI_SUMMARY_REQUEST = "## 지난 작업 요약 요청\n오늘은 {date}이야."
GEMINI_NOTIFY_REQUEST = "## 빌드 알림\n{text}"
GEMINI_ANALYSIS_REQUEST = (
    "## 빌드 실패 분석 요청\n프로젝트: {project}\n\n"
    "### 오류 로그\n{log}\n\n### 오류가 난 코드\n{code}\n\n### 바뀐 내용\n{diff}"
)
GEMINI_NONE_TEXT = "(없음)"
GEMINI_UNREADABLE_TEXT = "(읽지 못함)"
# 승인을 눌러줄 사람이 없으므로 파일, 명령, MCP 도구를 모두 자동 승인한다.
GEMINI_ALLOW_TOOLS = ["--dangerously-skip-permissions"]
# CI 알림처럼 외부에서 온 글이 섞인 질문은 도구를 못 쓰게 한다.
GEMINI_DENY_TOOLS = ["--settings", json.dumps({
    "permissions": {"allow": [], "deny": ["command(*)", "read_file(*)", "write_file(*)", "read_url(*)", "mcp(*)"]},
})]
