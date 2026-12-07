import threading
from abc import ABC, abstractmethod
from typing import ClassVar, TypeVar

TSingleton = TypeVar("TSingleton", bound="KSingleton")


class KSingleton(ABC):
    _instances: ClassVar[dict[type["KSingleton"], "KSingleton"]] = {}
    _instances_lock: ClassVar[threading.RLock] = threading.RLock()

    @classmethod
    def get_instance(cls: type[TSingleton]) -> TSingleton:
        with KSingleton._instances_lock:
            instance = KSingleton._instances.get(cls)

            if instance is None:
                instance = cls()
                KSingleton._instances[cls] = instance
        assert isinstance(instance, cls)
        return instance

    @abstractmethod
    def init(self) -> bool:
        pass

    @abstractmethod
    def deinit(self) -> None:
        pass
