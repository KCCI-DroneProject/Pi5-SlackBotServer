// Pi5-JenkinsServer가 검사하고 결과는 이 봇이 Slack에 올린다.
// 단계 구성, 빌드 시점, 알림은 Pi5-JenkinsServer의 vars/kdronePipeline.groovy가 정한다.
@Library('kdrone') _

kdronePipeline(
    project: 'Pi5-SlackBotServer',
    timeout: 10,
    // 빌드할 것이 없으므로 매일 새벽 정기 빌드는 끈다.
    nightly: '',
    // make check와 같은 타입 검사. 저장소 맨 위에서 돌려야 오류 위치가 저장소 기준 경로로 나와
    // Slack 알림에 GitHub 링크가 걸린다. .venv는 작업 폴더에 남겨 다음 검사에 다시 쓴다.
    test: '''
        [ -x .venv/bin/python ] || python3 -m venv .venv
        .venv/bin/pip install -q -r requirements.txt mypy==1.15.0
        MYPYPATH=K-Drone .venv/bin/mypy --strict K-Drone/KMain.py K-Drone/App K-Drone/Ci K-Drone/Command K-Drone/Net K-Drone/Manager K-Drone/System K-Drone/Utils
    '''
)
