FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# 의존성을 먼저 설치해 코드만 바뀔 때 이 레이어를 재사용한다.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY K-Drone/ K-Drone/

# 파일을 쓰지 않으므로 root가 아닌 사용자로 실행한다.
USER nobody

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"NOTIFY_PORT\", \"8080\")}/health', timeout=3)"

# exec 형식: python이 PID 1이 되어 docker stop의 SIGTERM을 직접 받고 정상 종료한다.
CMD ["python", "K-Drone/KMain.py"]
