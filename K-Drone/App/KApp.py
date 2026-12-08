import signal
from types import FrameType

from Manager.KCommandManager import KCommandManager
from Manager.KDataManager import KDataManager
from Manager.KEventManager import KEventManager
from Manager.KGeminiManager import KGeminiManager
from Manager.KNetworkManager import KNetworkManager
from Manager.KReminderManager import KReminderManager
from Manager.KSlackManager import KSlackManager
from System.KDefine import APP_NAME, APP_VERSION
from Utils.KLogger import init_klogger, KLOG_INFO


# 종료 신호를 받으면 일으켜 serve_forever()를 빠져나온다.
class KStopRequested(Exception):
    pass


def on_stop_signal(signal_number: int, frame: FrameType | None) -> None:
    raise KStopRequested(signal_number)


class KApp:
    def init(self) -> bool:
        init_klogger()
        KLOG_INFO("%s v%s 시작", APP_NAME, APP_VERSION)

        if not KDataManager.get_instance().init():
            return False

        if not KEventManager.get_instance().init():
            return False

        # Slack에 연결되자마자 온 커맨드와 멘션을 놓치지 않게 KSlackManager보다 먼저 구독한다.
        if not KCommandManager.get_instance().init():
            return False

        if not KGeminiManager.get_instance().init():
            return False

        # Slack에 연결되자마자 온 커맨드가 빈 목록을 저장하지 않게 먼저 읽는다.
        if not KReminderManager.get_instance().init():
            return False

        if not KSlackManager.get_instance().init():
            return False

        if not KNetworkManager.get_instance().init():
            return False

        return True

    def run(self) -> None:
        signal.signal(signal.SIGINT, on_stop_signal)
        signal.signal(signal.SIGTERM, on_stop_signal)

        try:
            KNetworkManager.get_instance().run()
        except KStopRequested as stop:
            KLOG_INFO("종료 신호 수신 (%s), 정리 중...", stop.args[0])

    # init()이 중간에 실패해도 부른다.
    def deinit(self) -> None:
        KNetworkManager.get_instance().deinit()
        KReminderManager.get_instance().deinit()
        KGeminiManager.get_instance().deinit()
        KSlackManager.get_instance().deinit()
        KCommandManager.get_instance().deinit()
        KEventManager.get_instance().deinit()
        KDataManager.get_instance().deinit()
