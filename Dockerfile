FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# 멘션에 답할 때 실행하는 Antigravity CLI(agy)와 커밋을 읽을 때 쓰는 git
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl git \
    && rm -rf /var/lib/apt/lists/* \
    && curl -fsSL https://antigravity.google/cli/install.sh -o /tmp/install-agy.sh \
    && bash /tmp/install-agy.sh --dir /usr/local/bin \
    && rm /tmp/install-agy.sh \
    && test -x /usr/local/bin/agy

# 의존성을 먼저 설치해 코드만 바뀔 때 이 레이어를 재사용한다.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY K-Drone/ K-Drone/
COPY Res/Text/ Res/Text/
COPY Res/Prompt/ Res/Prompt/
COPY Res/Emoji/ Res/Emoji/

# agy 로그인 정보가 볼륨(Config/)에 남아 다시 빌드해도 유지되게 한다.
ENV HOME=/app/Config/home

# root가 아닌 사용자로 실행한다. (compose에서는 Config/ 소유자로 바꾼다)
USER nobody

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import json, urllib.request; port = json.load(open('/app/Config/config.json')).get('notify_port', 8080); urllib.request.urlopen(f'http://127.0.0.1:{port}/health', timeout=3)"

# exec 형식: python이 PID 1이 되어 docker stop의 SIGTERM을 직접 받고 정상 종료한다.
CMD ["python", "K-Drone/KMain.py"]
