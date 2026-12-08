# Pi5-SlackBotServer

Slack notification bot for CI/CD pipelines, providing real-time build status, test results, deployment updates, and error alerts.

Raspberry Pi 5에서 동작하는 Python 서버다. (Python 3.10 이상, 외부 의존성은 `slack_sdk` 하나) CI 파이프라인이 HTTP로 이벤트를 보내면 Slack 채널에 메시지로 전달한다.

```
Jenkins (빌드 후) ──POST /notify──▶ Pi5-SlackBotServer ──chat.postMessage──▶ Slack 채널
```

## 1. Slack 앱 만들기

1. https://api.slack.com/apps 에서 **Create New App → Paste a manifest**를 고르고 워크스페이스를 선택한다.
2. [deploy/slack-app-manifest.json](deploy/slack-app-manifest.json) 내용을 붙여넣고 **Create**를 누른다. (봇 사용자와 `chat:write`, `channels:read`, `groups:read`, `files:write` 등의 권한이 설정된다)
   - 봇을 초대하지 않은 공개 채널에도 보내려면 `scopes.bot`에 `chat:write.public`도 추가한다.
3. 왼쪽 **OAuth & Permissions → Install to Workspace**를 누르고 승인한다.
4. 발급된 **Bot User OAuth Token** (`xoxb-...`)을 복사한다. → `slack_bot_token`
5. **Basic Information → App-Level Tokens**에서 `connections:write` 권한으로 토큰(`xapp-...`)을 발급한다. → `slack_app_token` (커맨드와 채널 입장·퇴장 이벤트를 받을 때만 필요)
6. 알림 받을 채널마다 `/invite @앱이름`으로 봇을 초대한다.

### 어느 채널로 보내나
- `slack_default_channel`을 비우면 **`/gem add`로 프로젝트를 추가한 채널**(공개·비공개)로 보낸다. 그 채널에 봇도 초대해야 한다.
- 한 채널로만 보내려면 채널 이름 클릭 → 정보 맨 아래의 **채널 ID** (`C0...`)를 `slack_default_channel`에 넣는다.
- 요청 본문에 `channel`을 넣으면 그 채널로만 보낸다.
- 앱 권한(scope)을 바꾼 뒤에는 **Reinstall to Workspace**를 눌러야 반영된다. 초대된 채널 목록 조회에 `channels:read`, `groups:read`가 필요하다.

### 커맨드
채널마다 받을 프로젝트를 정한다. 추가한 프로젝트의 알림만 오고, 추가한 프로젝트가 없는 채널에는 알림이 오지 않는다. 프로젝트 이름은 `/notify`의 `project`와 같아야 하고 대소문자는 구분하지 않는다. GitHub 저장소 이름으로 맞추면 커밋 정리에도 쓴다.

| 커맨드 | 설명 |
| --- | --- |
| `/gem add <프로젝트>` | 이 채널에서 받을 프로젝트 추가 |
| `/gem remove <프로젝트>` | 추가한 프로젝트 삭제 |
| `/gem list` | 이 채널에서 받는 프로젝트 보기 |
| `/gem help` | 커맨드 목록 |

`slack_default_channel`이나 요청의 `channel`로 채널을 지정하면 이 설정은 적용되지 않는다.

### 멘션으로 질문하기
채널에서 `@젬쨩 질문`을 보내면 제미나이가 스레드에 답한다. 구글 계정으로 로그인된 Antigravity CLI(`agy`)를 실행하므로 API 키가 필요 없다. 만든 파일은 `~/gemini-work`에 남는다. (Docker는 `Config/home/gemini-work`)

**주의:** `agy`가 파일 읽기·쓰기, 명령 실행, MCP 도구를 승인 없이 쓴다. 봇을 멘션할 수 있는 사람은 서버 계정 권한으로 무엇이든 시킬 수 있으니 믿는 사람만 있는 채널에 초대한다.

```bash
# 로컬 실행: 설치한 뒤 agy를 한 번 실행해 로그인
curl -fsSL https://antigravity.google/cli/install.sh | bash
agy

# Docker: 이미지에 설치되므로 로그인만 한 번 (Config/home에 저장되어 다시 빌드해도 유지)
docker compose build
docker compose run --rm slackbot sh -c 'mkdir -p "$HOME" && agy'
```

#### 커밋 정리
`/gem add <저장소 이름>`으로 추가한 채널에서 `@젬쨩 오늘 커밋 정리해줘`처럼 보내면 GitHub에서 모든 브랜치의 커밋을 읽어 정리한다. `이번 주`, `전체`처럼 기간을 말해도 된다. `KCCI-DroneProject`의 공개 저장소만 읽으므로 로그인이 필요 없다. 커밋 기록은 작업 폴더의 `commits/`에 받아 둔다.

#### Confluence 일일보고
`@젬쨩 일일보고 올려줘. 오늘 한 일: ...`처럼 보내면 오늘 커밋까지 모아 Confluence의 `일일 보고 기록` 폴더에 날짜별 페이지를 만든다. 규칙은 [Res/Prompt/GEMINI.md](Res/Prompt/GEMINI.md)에 있다. Atlassian MCP를 한 번 등록하고 로그인해야 한다. (`Config/home`에 저장)

```bash
docker compose run --rm slackbot agy mcp add atlassian https://mcp.atlassian.com/v2/mcp
docker compose run --rm slackbot agy      # /mcp → atlassian → Authenticate
```

로컬 실행은 `docker compose run --rm slackbot`을 빼고 같은 명령을 쓴다.

systemd 서비스는 홈 디렉터리를 쓸 수 없어 이 기능을 지원하지 않는다. (알림과 커맨드는 동작)

### 말투 바꾸기
봇이 하는 말은 [Res/Text/text.csv](Res/Text/text.csv)에 있다. 제미나이 답변의 말투와 규칙은 [Res/Prompt/GEMINI.md](Res/Prompt/GEMINI.md)에 있다. 고친 뒤 서버를 다시 시작한다. (Docker는 다시 빌드)

`text.csv`를 고칠 때:
- 같은 `key`를 여러 줄 쓰면 그중 하나를 무작위로 보낸다.
- `{project}`처럼 중괄호로 된 부분은 실제 값으로 바뀌므로 이름을 고치지 않는다. 줄바꿈은 `\n`으로 쓴다.
- `*굵게*` 바로 뒤에 한글을 붙이면 서식이 적용되지 않을 수 있으니 띄어 쓴다.

메시지에 붙는 이미지는 제미나이가 내용을 보고 고른다. 빌드 알림은 글을 먼저 보내고 이미지가 몇 초 뒤에 따라간다. 고르는 기준은 [Res/Prompt/GEMINI.md](Res/Prompt/GEMINI.md)에 있다.

이미지를 추가하려면 [Res/Emoji](Res/Emoji)에 이미지(PNG, JPG, GIF, WebP)를 넣고 [Res/Text/image.csv](Res/Text/image.csv)에 한 줄 추가한다. 이미지 전송에는 `files:write` 권한이 필요하고, 없으면 글만 보낸다.

| 열 | 내용 |
| --- | --- |
| `image` | 파일 이름에서 확장자를 뺀 것 |
| `description` | 언제 쓰는지. 제미나이가 이걸 보고 고른다 |

제미나이가 고를 수 없을 때(응답 실패, 일이 밀림, 고정 안내 문구)는 전체에서 무작위로 올린다.

이벤트는 Socket Mode로 받으므로 공개 URL이나 포트 개방이 필요 없다. 이벤트 구독 목록과 커맨드는 매니페스트에 들어 있다.

## 2. 설치 (로컬 실행·개발용)

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## 3. 실행

```bash
.venv/bin/python K-Drone/KMain.py
```

처음 실행하면 `Config/config.json`을 만들고 종료한다. 값을 채운 뒤 다시 실행한다. (git에서 제외됨)

| 항목 | 필수 | 설명 |
| --- | --- | --- |
| `slack_bot_token` | O | `xoxb-...` 봇 토큰 |
| `slack_app_token` |  | `xapp-...` 앱 토큰. 비우면 Slack 이벤트를 받지 않는다 |
| `slack_default_channel` |  | 채널 ID. 비우면 프로젝트를 추가한 채널 |
| `notify_token` | O | CI가 보낼 공유 비밀 (16자 이상, `openssl rand -hex 32`) |
| `notify_port` |  | 수신 포트(숫자), 기본 `8080` |

로그는 콘솔과 `Logs/KDrone.log`에 남는다. 자정이 지나면 지난 로그를 `KDrone.log.2026-12-08`처럼 날짜를 붙여 옮기고 15일 동안 보관한다.

### Docker로 24시간 실행 (권장)

```bash
# 처음 한 번: sudo 없이 docker를 쓰려면 docker 그룹에 추가 후 다시 로그인
sudo usermod -aG docker $USER

# docker-compose.yml의 user를 본인 id -u, id -g 값으로 맞추고 Config/config.json을 채운다.
docker compose up -d --build              # 빌드 + 백그라운드 실행
docker compose logs -f                    # 로그 보기
docker compose ps                         # 상태 (healthy 확인)
```

- `restart: unless-stopped`라서 프로세스가 죽거나 Pi가 재부팅돼도 다시 뜬다. (`docker compose down`으로 멈춘 경우는 제외)
- 코드를 바꾼 뒤에는 `docker compose up -d --build`로 다시 빌드한다. `config.json`만 바꿨으면 `docker compose restart`로 충분하다.
- `Config/`는 이미지에 들어가지 않고 볼륨으로 연결된다. `config.json`이 없으면 컨테이너가 만든다.
- 외부 포트는 `docker-compose.yml`의 `ports` 왼쪽 값으로 바꾼다. `notify_port`를 바꾸면 오른쪽 값도 맞춘다.
- `docker compose logs`의 로그는 10MB × 3개로 제한된다. 날짜별 로그 파일은 `Logs/`에 따로 남는다.

### systemd 서비스로 등록 (Docker를 쓰지 않을 때)

```bash
# 서비스는 /opt/pi5-slackbot 에서 실행한다. (ProtectHome 때문에 홈 디렉터리는 읽지 못함)
sudo mkdir -p /opt/pi5-slackbot
sudo cp -r K-Drone Res requirements.txt /opt/pi5-slackbot/
sudo python3 -m venv /opt/pi5-slackbot/.venv
sudo /opt/pi5-slackbot/.venv/bin/pip install -r /opt/pi5-slackbot/requirements.txt

sudo useradd --system --shell /usr/sbin/nologin pi5-slackbot
sudo install -d -m 700 -o pi5-slackbot -g pi5-slackbot /opt/pi5-slackbot/Config /opt/pi5-slackbot/Logs
sudo install -m 600 -o pi5-slackbot -g pi5-slackbot Config/config.json /opt/pi5-slackbot/Config/   # 값을 채운 파일
sudo install -m 644 deploy/pi5-slackbot.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now pi5-slackbot
journalctl -u pi5-slackbot -f
```

## 4. CI에서 알림 보내기

### API

`POST /notify` · 헤더 `Authorization: Bearer <notify_token>` · 본문 JSON

| 필드 | 필수 | 설명 |
| --- | --- | --- |
| `type` | O | `build` \| `test` \| `deploy` \| `error` |
| `project` | O | 프로젝트 이름 |
| `status` |  | `success`, `failure`, `started`, `cancelled` 등 (아이콘 결정) |
| `branch`, `commit` |  | 커밋은 앞 7자리만 표시 |
| `url` |  | 파이프라인·로그 링크 (`http(s)://`) |
| `message` |  | 테스트 요약, 오류 내용 등 (최대 3000바이트) |
| `channel` |  | 채널 ID. 비우면 `slack_default_channel`, 그것도 비면 프로젝트를 추가한 채널 |

응답: `202` 접수(전송은 비동기) · `200` 프로젝트를 추가한 채널이 없어 보내지 않음 · `400` 본문 오류 · `401` 토큰 불일치 · `413` 본문 64KB 초과 · `503` 서버 종료 중.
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

**토큰 등록**: Jenkins 관리 → Credentials에 *Secret text*로 `notify_token` 값을 넣고 ID를 `slackbot-notify-token`으로 한다. Jenkinsfile에 토큰을 직접 쓰지 않는다.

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
