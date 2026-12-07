import threading
from collections.abc import Callable
from typing import Any, TypeVar

from Manager.KSingleton import KSingleton
from System.KEvent import KEvent
from Utils.KLogger import KLOG_ERROR

TEvent = TypeVar("TEvent", bound=KEvent)


class KEventManager(KSingleton):

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.handlers: dict[type[KEvent], list[Callable[[Any], None]]] = {}

    def init(self) -> bool:
        return True

    def deinit(self) -> None:
        with self.lock:
            self.handlers.clear()

    def subscribe(self, event_type: type[TEvent], handler: Callable[[TEvent], None]) -> None:
        with self.lock:
            self.handlers.setdefault(event_type, []).append(handler)

    # 구독한 함수들을 emit()을 부른 스레드에서 구독한 순서대로 부른다. 오래 걸리는 일은 구독한 쪽에서 큐나 스레드로 넘긴다.
    def emit(self, event: KEvent) -> None:
        # 구독한 함수 안에서 subscribe()나 emit()을 불러도 막히지 않게 락 밖에서 부른다.
        with self.lock:
            handlers = list(self.handlers.get(type(event), []))

        for handler in handlers:
            try:
                handler(event)
            except Exception:
                # 한 곳이 실패해도 나머지 구독자에게는 전달한다.
                KLOG_ERROR("이벤트 처리 실패: %s", event, exc_info=True)
