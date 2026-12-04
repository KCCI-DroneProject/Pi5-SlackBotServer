
from Manager.KDataManager import KDataManager
from Manager.KSingleton import KSingleton
from Messenger.KSlackClient import KSlackClient
from Net.KNotifyServer import KNotifyServer
from Utils.KLogger import KLOG_INFO, KLOG_ERROR


class KNetworkManager(KSingleton):
    """HTTP 수신 서버(KNotifyServer)와 Slack 전송(KSlackClient)을 관리한다.

    start() → serve_forever() → stop() 순서로 쓴다. 설정은 KDataManager에서 받는다.
    """

    def __init__(self) -> None:
        self.slack_client: KSlackClient | None = None
        self.notify_server: KNotifyServer | None = None

    def start(self) -> bool:
        config = KDataManager.get_instance().config
        self.slack_client = KSlackClient(config.slack_bot_token, config.slack_default_channel)
        try:
            self.notify_server = KNotifyServer(config.notify_port, config.notify_token, self.slack_client)
        except OSError as error:
            KLOG_ERROR("포트 %d 열기 실패: %s", config.notify_port, error)
            self.stop()
            return False

        # 실제로는 0.0.0.0(모든 네트워크)에서 받는다. 127.0.0.1로 열면 다른 기기·Docker 포트 연결로 접속할 수 없다.
        KLOG_INFO("알림 수신 대기: http://127.0.0.1:%d (다른 기기에서는 http://<이 기기 IP>:%d)",
                    config.notify_port, config.notify_port)
        return True

    def serve_forever(self) -> None:
        if self.notify_server is None:
            raise RuntimeError("KNetworkManager.start()가 성공한 뒤에 serve_forever()를 호출해야 합니다.")
        self.notify_server.serve_forever()

    def stop(self) -> None:
        if self.notify_server is not None:
            self.notify_server.server_close()
            self.notify_server = None
        if self.slack_client is not None:
            self.slack_client.stop()
            self.slack_client = None
