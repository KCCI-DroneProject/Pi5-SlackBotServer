import threading
from typing import ClassVar, TypeVar

TSingleton = TypeVar("TSingleton", bound="KSingleton")


class KSingleton:
    """매니저 클래스의 싱글턴 베이스. 인스턴스는 get_instance()로만 얻는다.

    상속한 클래스마다 인스턴스가 하나씩 만들어지며, 생성자는 인자를 받지 않아야 한다.
    """

    _instances: ClassVar[dict[type["KSingleton"], "KSingleton"]] = {}
    # RLock: 한 매니저의 생성자 안에서 다른 매니저의 get_instance()를 불러도 막히지 않게 한다.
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
