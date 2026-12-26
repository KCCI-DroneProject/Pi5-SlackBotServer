# Pi5-SlackBotServer 작업 규칙

## 프로젝트
- Raspberry Pi 5(Linux, aarch64)에서 동작하는 CI/CD 알림용 Slack 봇 서버다. Python 3.10 이상.
- CI가 `POST /notify`로 보낸 이벤트를 Slack Web API(`chat.postMessage`)로 전달한다.
- 외부 의존성은 `requirements.txt`의 `slack_sdk` 하나다. HTTP 수신은 표준 라이브러리 `http.server`를 쓴다.
- 사용자와의 설명 및 주석은 한국어를 기본으로 하고, 코드 식별자는 영어로 작성한다.

## 폴더 구조
| 경로 | 내용 | 수정 |
| --- | --- | --- |
| `K-Drone/KMain.py` | 진입점 | 자유 |
| `K-Drone/App/` | 앱 시작·실행·종료(`KApp`) | 자유 |
| `K-Drone/Ci/` | CI 이벤트 검증(`KCiEvent`), 메시지 만들기(`KCiFormatter`) | 자유 |
| `K-Drone/Command/` | Slack 커맨드: 묶음마다 파일 하나(`KChannelCmd`, `KReminderCmd`, `KSysCmd`). `K_COMMAND`를 붙이면 자동 등록된다 | 자유 |
| `K-Drone/Net/` | HTTP 수신 서버(`KHttpServer`), Slack 전송(`KSlackClient`), Slack 이벤트 수신(`KSlackReceiver`), 제미나이 실행(`KGeminiClient`), GitHub 코드 읽기(`KGithubClient`) | 자유 |
| `K-Drone/Manager/` | 싱글턴 매니저: `KSingleton`(베이스), `KDataManager`(설정·알림 받는 채널·리마인더 저장), `KEventManager`(이벤트 구독·발행), `KGeminiManager`(멘션에 제미나이로 답장, 빌드 실패 분석), `KNetworkManager`(수신 서버), `KReminderManager`(정해진 시간에 리마인더 전송), `KSlackManager`(Slack 채널·메시지 전송·이벤트 처리) | 자유 |
| `K-Drone/System/` | `KDefine.py`(프로그램 이름·버전, 공용 상수), `KError.py`(예외 클래스, Slack 오류 글자), `KEvent.py`(이벤트 클래스) | 자유 |
| `K-Drone/Utils/` | 공용 유틸: `KCmd.py`(`K_COMMAND`, 커맨드 불러오기·실행), `KLogger.py`(KLOG_* 로그 함수), `KPath.py`(프로젝트 경로), `KEmoji.py`(이미지 고르기), `KCsv.py`(CSV 읽기), `KJson.py`(JSON 쓰기), `KText.py`(봇 문구) | 자유 |
| `Dockerfile`, `docker-compose.yml` | Docker 실행 (`Config/`는 이미지에 넣지 않는다) | 자유 |
| `Makefile` | 설치, 실행, 타입 검사, Docker 명령 모음 | 자유 |
| `Config/` | `config.json` (없으면 실행 시 자동 생성), `channels.json`, `reminders.json` (커맨드로 저장), `home/` (Docker의 agy 로그인 정보) | 커밋하지 않는다 |
| `Logs/` | 날짜별 로그 파일 (실행 시 자동 생성) | 커밋하지 않는다 |
| `Res/Text/text.csv` | 봇이 Slack에 보내는 문구 | 자유 |
| `Res/Text/image.csv` | 이미지별 설명 (제미나이가 고르는 기준) | 자유 |
| `Res/Emoji/` | 메시지와 함께 올리는 이미지 (파일 이름이 제미나이가 고르는 이름) | 자유 |
| `Res/Prompt/GEMINI.md` | 제미나이에게 주는 지시 (말투, 에모지, 빌드 알림, 빌드 실패 분석, 커밋 정리, 지난 작업 요약, 일일보고 규칙) | 자유 |
| `deploy/` | Slack 앱 매니페스트, systemd 유닛 | 실제 토큰을 넣지 않는다 |
| `Jenkinsfile` | Pi5-JenkinsServer의 타입 검사 (`make check`와 같음) | 자유 |

- 모듈은 패키지 디렉터리(`__init__.py` 포함) 안에 둔다. 새 기능 묶음이 생기면 `K-Drone/` 아래에 패키지를 추가한다.
- `slack`은 `slack_sdk`가 설치하는 패키지 이름과 겹치므로 패키지 이름으로 쓰지 않는다.
- 전역으로 하나만 있어야 하는 관리 객체는 `Manager/`에 두고 `KSingleton`을 상속한다. 인스턴스는 생성자 대신 `get_instance()`로 얻는다. `init()`과 `deinit()`은 반드시 구현한다.
- 이벤트는 `System/KEvent.py`에 `KEvent`를 상속한 클래스로 만들고, `KEventManager`의 `subscribe()`와 `emit()`으로 주고받는다. 구독은 매니저의 `init()`에서 한다.
- 직접 만드는 예외는 `System/KError.py`에 둔다.
- Slack 커맨드는 `Command/K*Cmd.py`에 함수로 만들고 `@K_COMMAND("이름", "<입력값>")`을 붙인다. 등록은 자동이며, 도움말 설명은 `text.csv`에 `HELP_이름`으로 추가한다.
- Slack에 보내는 문구는 코드에 직접 쓰지 않고 `Res/Text/text.csv`에 추가한 뒤 `KText.get("key", 이름=값)`으로 가져온다. 값은 `KText`가 mrkdwn 이스케이프한다. 로그와 HTTP 응답은 제외한다.
- 설정은 `KDataManager.get_instance().config`로 받는다. 설정 파일을 직접 읽지 않는다.
- import는 `from <패키지>.<모듈> import ...` 형태로 쓴다. (`KMain.py`를 실행하면 `K-Drone/`이 import 경로가 된다)

## 코딩 컨벤션 — 팀 Python 규칙
모든 Python 코드는 아래 팀 규칙을 따른다.

### 하지 말아야 할 것
- 없음

### 하면 좋은 것
- 매개변수에 타입을 지정한다. (자동완성이 되고 타입을 추측할 필요가 없다) 반환값도 지정한다.
- 모듈화할 때는 디렉터리를 하나 만들고 `__init__.py`를 둔다.

### 이름 규칙
| 대상 | 규칙 | 예시 |
| --- | --- | --- |
| 클래스 | `K` + PascalCase | `KTest`, `KSlackClient` |
| 함수·메서드 | snake_case (Python 관례) | `get_area_of_circle()`, `parse_ci_event()` |
| 이벤트 함수 | 함수 규칙 + `on_` 접두사 (언어와 무관한 공통 규칙) | `on_collision()`, `on_low_battery()`, `on_signal_lost()` |
| 변수·매개변수 | snake_case | `x_pos`, `y_pos` |
| 상수 | 대문자 + SNAKE_CASE | `MAX_CLIENTS`, `MAX_COMMANDS` |

```python
MAX_CLIENTS = 100
MAX_COMMANDS = 300


class KTest:
    def __init__(self, value: int):
        self.value = value

    def print_value(self) -> None:
        print(self.value)


def get_area_of_circle(radius: float) -> float:
    PI = 3.14
    return radius ** 2 * PI


class KDrone:
    # 드론 충돌 발생
    def on_collision(self) -> None:
        pass

    # 배터리 잔량 부족
    def on_low_battery(self) -> None:
        pass

    # 배터리 소진
    def on_battery_depleted(self) -> None:
        pass

    # 통신 두절
    def on_signal_lost(self) -> None:
        pass
```

### 이 프로젝트 추가 규칙
- 패키지 디렉터리는 PascalCase, 모듈 파일은 `K` + PascalCase로 그 파일의 대표 클래스 이름과 맞춘다. (`Net/KSlackClient.py` → `KSlackClient`, 진입점은 `KMain.py`) workspace의 C++ 프로젝트(`KMain.cpp`, `KLogger.h`)와 같은 규칙이다. `__init__.py`는 예외.
- 리눅스는 대소문자를 구분하므로 import 경로도 폴더·파일 이름과 정확히 맞춘다. (`from Net.KSlackClient import KSlackClient`)
- 라이브러리가 이름을 정해둔 재정의 메서드(`http.server`의 `do_GET`, `do_POST` 등)는 이름 규칙의 예외로 그대로 쓴다.
- 로그 함수 `KLOG_DEBUG`, `KLOG_INFO`, `KLOG_WARN`, `KLOG_ERROR`는 STM·ESP·C++ 프로젝트와 이름을 맞추기 위해 대문자를 쓰는 예외다. ESP32 펌웨어의 매크로와 이름을 맞춘 `K_COMMAND`도 같다.
- 인덱스처럼 바로 의미가 보이는 숫자는 상수화하지 않는다. 의미가 드러나지 않는 숫자는 알아보기 쉬운 이름의 상수로 만든다. 서버 동작 상수는 `System/KDefine.py`에, 메시지·로그 형식처럼 한 모듈의 내용인 상수는 그 모듈에 둔다.
- 타입 지정은 `mypy --strict`를 통과하는 수준을 유지한다.
- 데이터 묶음은 `@dataclass(frozen=True)`로 만든다.
- 문자열 조립은 f-string을 쓴다. 단, 로그 메시지는 printf 형식 인자로 넘긴다. (`KLOG_INFO("포트 %d", port)`)
- 로그는 `Utils/KLogger.py`의 `KLOG_*`로만 남긴다. `print()`나 `logging`을 직접 쓰지 않는다. 예외 트레이스백이 필요하면 `except` 안에서 `KLOG_ERROR(..., exc_info=True)`를 쓴다.

## 최소 구현 원칙 — Ponytail 기반
공식 원칙: https://github.com/DietrichGebert/ponytail/blob/main/AGENTS.md
이 문서는 프로젝트용 요약 규칙이며 플러그인 설치나 훅·명령어 활성화를 의미하지 않는다.

- 요구사항을 완전히 만족하는 가장 작은 변경을 선택한다. 요청하지 않은 기능, 미래용 옵션, 래퍼, 추상화 계층은 추가하지 않는다.
- 기존 프로젝트 구현 → Python 표준 라이브러리 → 이미 쓰는 의존성(`slack_sdk`) → 필요한 최소 직접 구현 순서로 검토한다. 몇 줄을 줄이려고 의존성을 추가하지 않는다.
- 줄 수보다 가독성과 정확성을 우선한다. 난해한 한 줄 표현, 메타프로그래밍 남용, 의미 없는 축약을 피한다.
- 변경 전에 호출부와 영향을 받는 코드를 검색한다. 공통 원인을 한 곳에서 고치고 필요한 연결부까지 완료한다.
- 입력 검증, 인증, 오류 처리, 타임아웃, 재시도·큐 상한, 스레드 안전성은 간결화를 이유로 제거하지 않는다.
- 주석은 코드로 드러나지 않는 이유를 짧게 설명한다. 알려진 임시 제약은 `shortcut: <제약>, <개선이 필요한 조건>`으로 기록한다.
- 검색은 `rg`(없으면 `grep -rn`)로 범위를 좁히고, 이미 확인한 내용을 불필요하게 다시 읽지 않는다. 문서·로그·답변은 필요한 정보 위주로 유지한다.

## 서버 구현 규칙
- 스레드 간 공유 데이터는 `threading.Lock` / `threading.Condition`을 `with` 블록으로 보호한다. 락을 잡은 채로 네트워크 I/O를 하지 않는다.
- 대기는 바쁜 루프 대신 `Condition.wait_for`, `Event.wait` 등을 쓴다.
- 외부 입력(HTTP 요청)은 크기·시간 제한과 인증을 거친 뒤 처리한다. 수신 스레드가 Slack 전송 때문에 막히지 않게 큐로 분리한다.
- Slack 메시지에 넣는 사용자 입력은 mrkdwn 이스케이프(`&`, `<`, `>`)를 거친다. (`<!channel>` 등 멘션 주입 방지)
- 멘션에 답할 때 `agy`는 파일·명령·MCP 도구를 모두 자동 승인해서 실행한다. (사용자 결정) CI 알림의 이미지를 고르거나 빌드 실패를 분석할 때는 도구를 막는다. 멘션할 수 있는 사람은 서버 계정 권한으로 무엇이든 시킬 수 있다.
- 백그라운드 스레드는 예상 못 한 예외로 죽지 않게 로그를 남기고 계속한다.
- 토큰(`slack_bot_token`, `slack_app_token`, `notify_token`)은 로그·응답·커밋에 남기지 않는다. 설정은 `Config/config.json`으로만 받는다.

## 검증 및 보고
- 코드 변경 후 `make check`로 타입을 확인한다. (문서만 바꾼 경우 생략)
- HTTP 동작은 서버를 띄우고 `curl`로 `/health`, `/notify`(정상·인증 실패·잘못된 본문)를 확인한다.
- 실제 Slack 워크스페이스 전송은 토큰 없이 확인할 수 없으므로, 실제 환경에서 확인해야 할 항목을 보고에 명시한다.
- 사용자 변경을 보존하고, 완료 전에 diff를 확인해 작업 범위 밖 변경이 없는지 살핀다.
- 결과는 변경 내용과 검증 결과를 간결하게 보고한다. 확인하지 못한 동작과 실제 남은 제약이 있으면 명시한다.
