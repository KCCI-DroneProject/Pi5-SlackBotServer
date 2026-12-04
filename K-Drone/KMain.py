import signal
import sys
from types import FrameType

from Manager.KDataManager import KDataManager
from Manager.KNetworkManager import KNetworkManager
from Utils.KLogger import init_klogger, KLOG_INFO


class KStopRequested(Exception):
    """SIGINT/SIGTERM 수신. serve_forever 루프를 빠져나오는 데 쓴다."""


def on_stop_signal(signal_number: int, frame: FrameType | None) -> None:
    raise KStopRequested(signal_number)


def main() -> int:
    init_klogger()

    if not KDataManager.get_instance().load():
        return 1

    network_manager = KNetworkManager.get_instance()
    if not network_manager.start():
        return 1

    signal.signal(signal.SIGINT, on_stop_signal)
    signal.signal(signal.SIGTERM, on_stop_signal)
    try:
        network_manager.serve_forever()
    except KStopRequested as stop:
        KLOG_INFO("종료 신호 수신 (%s), 정리 중...", stop.args[0])
    finally:
        network_manager.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
