
from Manager.KDataManager import KDataManager
from Manager.KSingleton import KSingleton
from Messenger.KSlackClient import KSlackClient
from Net.KHttpServer import KHttpServer
from Utils.KLogger import KLOG_INFO, KLOG_ERROR

# 모든 네트워크에서 받는다. 127.0.0.1로 열면 다른 기기·Docker 포트 연결로 접속할 수 없다.
LISTEN_HOST = "0.0.0.0"


class KNetworkManager(KSingleton):

    def __init__(self) -> None:
        self.slack_client: KSlackClient | None = None
        self.http_server: KHttpServer | None = None

    def init(self) -> bool:
        config = KDataManager.get_instance().config
        self.slack_client = KSlackClient(config.slack_bot_token, config.slack_default_channel)
        try:
            self.http_server = KHttpServer(LISTEN_HOST, config.notify_port, config.notify_token, self.slack_client)
        except OSError as error:
            KLOG_ERROR("포트 %d 열기 실패: %s", config.notify_port, error)
            self.deinit()
            return False

        KLOG_INFO("알림 수신 대기: http://0.0.0.0:%d (다른 기기에서는 http://<이 기기 IP>:%d)",
                    config.notify_port, config.notify_port)
        return True

    def run(self) -> None:
        if self.http_server is None:
            raise RuntimeError("KNetworkManager.init()이 성공한 뒤에 run()을 호출해야 합니다.")
        self.http_server.serve_forever()

    def deinit(self) -> None:
        if self.http_server is not None:
            self.http_server.server_close()
            self.http_server = None
        if self.slack_client is not None:
            self.slack_client.stop()
            self.slack_client = None
