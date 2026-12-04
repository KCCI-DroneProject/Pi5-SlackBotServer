# Pi5-SlackBotServer

Slack notification bot for CI/CD pipelines, providing real-time build status, test results, deployment updates, and error alerts.

Raspberry Pi 5에서 동작하는 Python 서버다. (Python 3.10 이상, 외부 의존성은 `slack_sdk` 하나) CI 파이프라인이 HTTP로 이벤트를 보내면 Slack 채널에 메시지로 전달한다.

```
Jenkins (빌드 후) ──POST /notify──▶ Pi5-SlackBotServer ──chat.postMessage──▶ Slack 채널
```

## 1. Slack 앱 만들기

1. https://api.slack.com/apps 에서 **Create New App → Paste a manifest**를 고르고 워크스페이스를 선택한다.
2. [deploy/slack-app-manifest.json](deploy/slack-app-manifest.json) 내용을 붙여넣고 **Create**를 누른다. (봇 사용자와 `chat:write`, `channels:read`, `groups:read` 권한이 설정된다)
   - 봇을 초대하지 않은 공개 채널에도 보내려면 `scopes.bot`에 `chat:write.public`도 추가한다.
3. 왼쪽 **OAuth & Permissions → Install to Workspace**를 누르고 승인한다.
4. 발급된 **Bot User OAuth Token** (`xoxb-...`)을 복사한다. → `SLACK_BOT_TOKEN`
5. 알림 받을 채널마다 `/invite @앱이름`으로 봇을 초대한다.

### 어느 채널로 보내나
- `SLACK_DEFAULT_CHANNEL`을 비우면 **봇이 초대된 모든 채널**(공개·비공개)로 보낸다. 채널을 추가·제외하려면 봇을 초대·내보내기만 하면 된다.
- 한 채널로만 보내려면 채널 이름 클릭 → 정보 맨 아래의 **채널 ID** (`C0...`)를 `SLACK_DEFAULT_CHANNEL`에 넣는다.
- 요청 본문에 `channel`을 넣으면 그 채널로만 보낸다.
- 앱 권한(scope)을 바꾼 뒤에는 **Reinstall to Workspace**를 눌러야 반영된다. 초대된 채널 목록 조회에 `channels:read`, `groups:read`가 필요하다.

Slack 쪽 설정은 이게 전부다. 이 서버는 메시지를 보내기만 하므로 Event Subscriptions, Socket Mode, 공개 URL 등록이 필요 없다.

## 2. 설치 (로컬 실행·개발용)

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## 3. 실행

```bash
cp deploy/pi5-slackbot.env.example .env   # 값 채우기 (.env는 git에서 제외됨)
set -a; source .env; set +a
.venv/bin/python K-Drone/KMain.py
```

| 환경 변수 | 필수 | 설명 |
| --- | --- | --- |
| `SLACK_BOT_TOKEN` | O | `xoxb-...` 봇 토큰 |
| `SLACK_DEFAULT_CHANNEL` |  | 채널 ID. 비우면 봇이 초대된 모든 채널 |
| `NOTIFY_TOKEN` | O | CI가 보낼 공유 비밀 (16자 이상, `openssl rand -hex 32`) |
| `NOTIFY_PORT` |  | 수신 포트, 기본 `8080` |

### Docker로 24시간 실행 (권장)

```bash
# 처음 한 번: sudo 없이 docker를 쓰려면 docker 그룹에 추가 후 다시 로그인
sudo usermod -aG docker $USER

cp deploy/pi5-slackbot.env.example .env   # 값 채우기 (이미 있으면 생략)
docker compose up -d --build              # 빌드 + 백그라운드 실행
docker compose logs -f                    # 로그 보기
docker compose ps                         # 상태 (healthy 확인)
```

- `restart: unless-stopped`라서 프로세스가 죽거나 Pi가 재부팅돼도 다시 뜬다. (`docker compose down`으로 멈춘 경우는 제외)
- 코드를 바꾼 뒤에는 `docker compose up -d --build`로 다시 빌드한다. `.env`만 바꿨으면 `docker compose up -d`로 충분하다.
- `.env`는 이미지에 들어가지 않는다. (`.dockerignore`) 컨테이너 실행 시 환경 변수로만 전달된다.
- 로그는 10MB × 3개로 제한된다.

### systemd 서비스로 등록 (Docker를 쓰지 않을 때)

```bash
# 서비스는 /opt/pi5-slackbot 에서 실행한다. (ProtectHome 때문에 홈 디렉터리는 읽지 못함)
sudo mkdir -p /opt/pi5-slackbot
sudo cp -r K-Drone requirements.txt /opt/pi5-slackbot/
sudo python3 -m venv /opt/pi5-slackbot/.venv
sudo /opt/pi5-slackbot/.venv/bin/pip install -r /opt/pi5-slackbot/requirements.txt

sudo install -m 600 deploy/pi5-slackbot.env.example /etc/pi5-slackbot.env   # 값 채우기
sudo install -m 644 deploy/pi5-slackbot.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now pi5-slackbot
journalctl -u pi5-slackbot -f
```

## 4. CI에서 알림 보내기

### API

`POST /notify` · 헤더 `Authorization: Bearer <NOTIFY_TOKEN>` · 본문 JSON

| 필드 | 필수 | 설명 |
| --- | --- | --- |
| `type` | O | `build` \| `test` \| `deploy` \| `error` |
| `project` | O | 프로젝트 이름 |
| `status` |  | `success`, `failure`, `started`, `cancelled` 등 (아이콘 결정) |
| `branch`, `commit` |  | 커밋은 앞 7자리만 표시 |
| `url` |  | 파이프라인·로그 링크 (`http(s)://`) |
| `message` |  | 테스트 요약, 오류 내용 등 (최대 3000바이트) |
| `channel` |  | 채널 ID. 비우면 `SLACK_DEFAULT_CHANNEL`, 그것도 비면 봇이 초대된 모든 채널 |

응답: `202` 접수(전송은 비동기) · `400` 본문 오류 · `401` 토큰 불일치 · `413` 본문 64KB 초과.
상태 확인: `GET /health` → `200 ok`.

### curl

```bash
curl -fsS -X POST http://<pi5-주소>:8080/notify \
  -H "Authorization: Bearer $NOTIFY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"type":"build","status":"failure","project":"Pi5-ControlServer","branch":"main","commit":"77683bb","message":"3개 테스트 실패"}'
```

### Jenkins

**push 감지** (둘 중 하나)
- GitHub Webhook: 저장소 Settings → Webhooks에 `http://<jenkins주소>/github-webhook/` 등록, Job에서 *GitHub hook trigger for GITScm polling* 체크. 즉시 반응하지만 GitHub가 Jenkins에 접근할 수 있어야 한다. (사내망·Pi라면 Cloudflare Tunnel 등 필요)
- Poll SCM: Job의 *Poll SCM*에 `H/5 * * * *`. 외부 접속이 필요 없고 최대 5분 늦게 반응한다.

**토큰 등록**: Jenkins 관리 → Credentials에 *Secret text*로 `NOTIFY_TOKEN` 값을 넣고 ID를 `slackbot-notify-token`으로 한다. Jenkinsfile에 토큰을 직접 쓰지 않는다.

**Jenkinsfile** (빌드 에이전트에 `jq`, `curl` 필요)

```groovy
pipeline {
    agent any
    environment {
        SLACKBOT_URL = 'http://<pi5-ip>:8080'
    }
    stages {
        stage('Build') {
            steps {
                sh 'echo build'   // 실제 빌드·테스트
            }
        }
    }
    post {
        always {
            // currentBuild는 Groovy 값이라 환경 변수로 넘긴다.
            // sh는 ''' 문자열로 써서 Groovy가 아닌 셸이 변수를 풀게 한다. (토큰이 Groovy 문자열에 섞이지 않음)
            withEnv(["BUILD_STATUS=${currentBuild.currentResult}"]) {
                withCredentials([string(credentialsId: 'slackbot-notify-token', variable: 'NOTIFY_TOKEN')]) {
                    sh '''
                        jq -n --arg status "$BUILD_STATUS" --arg project "$JOB_NAME" --arg branch "${GIT_BRANCH:-}" \
                              --arg commit "${GIT_COMMIT:-}" --arg url "$BUILD_URL" \
                              '{type:"build", status:($status|ascii_downcase), project:$project, branch:$branch, commit:$commit, url:$url}' |
                        curl -fsS -X POST "$SLACKBOT_URL/notify" \
                             -H "Authorization: Bearer $NOTIFY_TOKEN" \
                             -H "Content-Type: application/json" \
                             --data-binary @- || echo "Slack 알림 전송 실패 (빌드 결과에는 영향 없음)"
                    '''
                }
            }
        }
    }
}
```

Jenkins 결과값 `SUCCESS` / `FAILURE` / `UNSTABLE` / `ABORTED`는 소문자로 바뀌어 각각 ✅ / ❌ / ⚠️ / 🚫 아이콘이 된다.

Jenkins가 Pi5(`<pi5-ip>:8080`)에 접근할 수 있어야 한다. 같은 LAN이면 그대로 되고, 아니라면 Tailscale 같은 터널을 쓴다. 이 서버는 HTTP만 지원하므로 인터넷에 직접 노출하지 않는다.

## 구조

| 경로 | 내용 |
| --- | --- |
| `K-Drone/KMain.py` | 진입점. 로그 설정, 종료 시그널 처리 |
| `K-Drone/Net/KNotifyServer.py` | `KNotifyServer`: HTTP 수신 (`http.server`), 토큰 인증, 크기·시간 제한 |
| `K-Drone/App/KCiEvent.py` | `KCiEvent`: 요청 검증, Slack 메시지 포맷 (mrkdwn 이스케이프) |
| `K-Drone/Messenger/KSlackClient.py` | `KSlackClient`: 전송 큐·스레드, 재시도와 429 처리는 `slack_sdk`에 위임 |
| `K-Drone/Manager/KSingleton.py` | `KSingleton`: 매니저 싱글턴 베이스 (`get_instance()`) |
| `K-Drone/Manager/KDataManager.py` | `KDataManager`: 환경 변수 설정(`KConfig`) 로드·제공 |
| `K-Drone/Manager/KNetworkManager.py` | `KNetworkManager`: 수신 서버·Slack 전송 시작·정지 |
| `K-Drone/Utils/KLogger.py` | `KLOG_DEBUG/INFO/WARN/ERROR`: 팀 공통 로그 함수 (logging 연결) |
| `Dockerfile`, `docker-compose.yml` | Docker 실행 |
| `res/` | 이미지 리소스 |
| `deploy/` | Slack 앱 매니페스트, systemd 유닛, 환경 변수 예시 |

작업 규칙은 [AGENTS.md](AGENTS.md)를 따른다.
