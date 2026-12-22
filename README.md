# Pi5-SlackBotServer

Raspberry Pi 5에서 동작하는 K-Drone 팀의 Slack 봇 젬쨩. (Python 3.10 이상)

- CI 빌드 결과를 Slack 채널에 알린다.
- 멘션하면 제미나이가 답하고, GitHub 커밋과 일일보고를 정리한다.

```
Jenkins ──POST /notify──▶ 젬쨩 ──▶ Slack 채널
Slack 멘션·커맨드 ──────▶ 젬쨩 ──▶ 답장
```

## 시작하기

1. [Slack 앱](#slack-앱-만들기)을 만들고 토큰 두 개를 받는다.
2. `make install`, `make run`을 실행하면 `Config/config.json`이 생긴다. [값](#설정)을 채운다.
3. `make login`으로 구글 계정에 로그인한다. (처음 한 번)
4. `make up`으로 실행한다. Pi를 재부팅해도 다시 뜬다.
5. 알림 받을 채널에 봇을 초대하고 `/gem add`를 입력한다.

Docker 권한 오류가 나면 `sudo usermod -aG docker $USER`를 실행하고 다시 로그인한다.

제미나이가 `agentapi` 권한 오류(`permission denied`)로 명령을 실행하지 못하면 `Config/`에 root 소유 파일이 섞인 것이다. 봇을 실행하는 계정으로 저장소 폴더에서 `sudo chown -R $(id -u):$(id -g) Config Logs`를 실행한다. 재시작은 필요 없다. root 셸에서 `make`를 실행하면 다시 생길 수 있다.

## 명령

| 명령 | 설명 |
| --- | --- |
| `make up` | 빌드하고 실행 (코드나 문구를 바꿨을 때도) |
| `make update` | 최신 코드를 받아(`git pull`) 다시 빌드하고 교체 |
| `make restart` | 재시작 (`config.json`만 바꿨을 때) |
| `make down` | 중지 |
| `make logs` / `make status` | 로그 / 상태 보기 |
| `make login` | 제미나이 로그인 |
| `make confluence` | Confluence 연결 |
| `make run` | Docker 없이 로컬에서 실행 |
| `make check` | 타입 검사 |

로그는 `Logs/`에도 날짜별로 15일 동안 남는다. 로컬에서 제미나이를 쓰려면 [Antigravity CLI](https://antigravity.google/cli/install.sh)를 설치하고 `agy`를 한 번 실행해 로그인한다.

## Slack에서 쓰기

| 입력 | 동작 |
| --- | --- |
| `/gem add` | 이 채널에서 알림 받기 |
| `/gem remove` | 이 채널에서 알림 그만 받기 |
| `/gem list` | 알림 받는 채널 보기 |
| `/gem remind <평일\|주말\|매일> <시:분> <내용>` | 이 채널에 정해진 시간마다 리마인더 올리기 |
| `/gem reminders` | 이 채널의 리마인더 보기 |
| `/gem resend <번호>` | 오늘 시간이 지난 리마인더를 지금 다시 올리기 |
| `/gem unremind <번호>` | 리마인더 삭제 |
| `/gem help` | 커맨드 목록 |
| `@젬쨩 질문` | 제미나이가 스레드에 답장. 스레드에서 부르면 앞 대화도 읽는다 |
| `@젬쨩 오늘 커밋 정리해줘` | 팀 저장소의 커밋 정리 (`이번 주`, 저장소 이름도 가능, 공개 저장소만) |
| `@젬쨩 일일보고 올려줘` | 스레드에 적힌 할 일과 오늘 커밋을 Confluence에 작성 (`make confluence` 필요) |

**일일보고:** `/gem remind 평일 09:00 금일 일일보고! 오늘 할 일 스레드에 적어줘`를 등록해 두고, 올라온 글의 스레드에 각자 할 일을 적은 뒤 그 스레드에서 `@젬쨩 일일보고 올려줘`를 보낸다. 봇이 꺼져 있을 때 지나간 리마인더는 자동으로 올리지 않으니 `/gem resend <번호>`로 올린다.

**지난 작업 요약:** 리마인더 내용에 `{요약}`을 쓰면 그 자리에 마지막으로 작업한 날의 커밋 요약이 들어간다. 제미나이가 쓰므로 보통 1분쯤 늦게 올라온다.

**주의:** 제미나이는 파일, 명령, MCP 도구를 승인 없이 쓴다. 멘션할 수 있는 사람은 봇 권한으로 무엇이든 시킬 수 있으니 믿는 사람만 있는 채널에 초대한다.

## Slack 앱 만들기

1. https://api.slack.com/apps 에서 **Create New App → Paste a manifest**를 고르고 [deploy/slack-app-manifest.json](deploy/slack-app-manifest.json)을 붙여넣는다.
2. **OAuth & Permissions → Install to Workspace**를 누르고 `xoxb-...` 토큰을 복사한다.
3. **Basic Information → App-Level Tokens**에서 `connections:write` 권한으로 `xapp-...` 토큰을 발급한다.

권한을 바꾼 뒤에는 **Reinstall to Workspace**를 눌러야 반영된다.

## 설정

`Config/config.json` (git에 올라가지 않는다)

| 항목 | 필수 | 설명 |
| --- | --- | --- |
| `slack_bot_token` | O | `xoxb-...` 토큰 |
| `slack_app_token` |  | `xapp-...` 토큰. 비우면 커맨드와 멘션을 받지 않는다 |
| `slack_default_channel` |  | 채널 ID. 넣으면 모든 알림을 이 채널로만 보낸다 |
| `notify_token` | O | CI가 보낼 비밀 값 (16자 이상, `openssl rand -hex 32`) |
| `notify_port` |  | 수신 포트, 기본 `8080`. 바꾸면 `docker-compose.yml`의 `ports`도 맞춘다 |

## CI에서 알림 보내기

```bash
curl -X POST http://<pi5-주소>:8080/notify \
  -H "Authorization: Bearer <notify_token>" \
  -H "Content-Type: application/json" \
  -d '{"type":"build","project":"Pi5-ControlServer","status":"success"}'
```

| 필드 | 필수 | 설명 |
| --- | --- | --- |
| `type` | O | `build` \| `test` \| `deploy` \| `error` |
| `project` | O | 프로젝트 이름. 알림 제목에 보인다 |
| `status` |  | `success`, `failure`, `unstable`, `started`, `cancelled` 등 |
| `branch`, `commit` |  | 브랜치, 커밋 |
| `last_success_commit` |  | 마지막으로 성공한 빌드의 커밋. 실패 원인을 찾을 때 그 뒤에 바뀐 내용을 본다 |
| `repo` |  | GitHub 저장소 주소(`https://...`). 넣으면 커밋, `message`의 커밋 목록(`• 해시 제목`), 오류가 난 줄에 링크를 건다 |
| `url` |  | 빌드 링크 |
| `message` |  | 테스트 요약, 오류 내용 등 (최대 5000바이트) |
| `channel` |  | 채널 ID. 넣으면 그 채널로만 보낸다 |

**빌드 실패 분석:** `status`가 `failure`이고 `message`가 있으면 제미나이가 원인과 고칠 줄을 찾아 뒤따라 올린다. 보통 1분 안에 올라온다. 코드는 `repo`와 `commit`으로 GitHub에서 읽으며, 공개 저장소만 된다. 못 읽으면 오류 내용만 보고 판단한다.

| 응답 | 뜻 |
| --- | --- |
| `202` | 접수 |
| `200` | `/gem add`로 추가한 채널이 없어 보내지 않음 |
| `400` / `401` / `413` | 본문 오류 / 토큰 불일치 / 본문 64KB 초과 |
| `503` | 서버 종료 중 |

**Jenkins:** 빌드 알림은 [Pi5-JenkinsServer](https://github.com/KCCI-DroneProject/Pi5-JenkinsServer)의 공용 파이프라인(`kdronePipeline`)이 보낸다. 저장소 추가 방법은 그 README를 따른다. Jenkins Credentials에 *Secret text*로 `notify_token`을 넣고 ID를 `slackbot-notify-token`으로 한다.

이 서버는 HTTP만 지원하므로 인터넷에 직접 열지 않는다.

## 말투와 이미지 바꾸기

| 파일 | 내용 |
| --- | --- |
| [Res/Text/text.csv](Res/Text/text.csv) | 고정 문구. 같은 `key`가 여러 줄이면 무작위로 하나를 쓴다. `{project}` 같은 이름은 고치지 않는다 |
| [Res/Prompt/GEMINI.md](Res/Prompt/GEMINI.md) | 제미나이의 말투와 규칙 |
| [Res/Emoji](Res/Emoji), [Res/Text/image.csv](Res/Text/image.csv) | 에모지 이미지와 설명. 이미지를 넣고 `image.csv`에 한 줄 추가한다 |
