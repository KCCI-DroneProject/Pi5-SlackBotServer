import logging
import signal
import sys
from types import FrameType

from messenger.slack_client import KSlackClient
from net.notify_server import KNotifyServer
from utils.config import load_config

logger = logging.getLogger("main")


class KStopRequested(Exception):
    """SIGINT/SIGTERM 수신. serve_forever 루프를 빠져나오는 데 쓴다."""


def on_stop_signal(signal_number: int, frame: FrameType | None) -> None:
    raise KStopRequested(signal_number)


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")

    config = load_config()
    if config is None:
        return 1

    slack_client = KSlackClient(config.slack_bot_token, config.slack_default_channel)
    try:
        server = KNotifyServer(config.notify_port, config.notify_token, slack_client)
    except OSError as error:
        logger.error("포트 %d 열기 실패: %s", config.notify_port, error)
        slack_client.stop()
        return 1

    signal.signal(signal.SIGINT, on_stop_signal)
    signal.signal(signal.SIGTERM, on_stop_signal)
    logger.info("알림 수신 대기: 0.0.0.0:%d", config.notify_port)
    try:
        server.serve_forever()
    except KStopRequested as stop:
        logger.info("종료 신호 수신 (%s), 정리 중...", stop.args[0])
    finally:
        # 수신을 먼저 닫고 전송 스레드를 정지한다.
        server.server_close()
        slack_client.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
