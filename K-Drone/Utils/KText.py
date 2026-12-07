import csv
import random
from typing import ClassVar

from Utils.KLogger import KLOG_ERROR
from Utils.KPath import get_text_path


class KText:
    _texts: ClassVar[dict[str, list[str]]] = {}

    # KDataManager.init()에서 한 번 부른다.
    @classmethod
    def load(cls) -> bool:
        texts: dict[str, list[str]] = {}

        try:
            # utf-8-sig: 엑셀에서 저장하면 파일 앞에 붙는 BOM을 무시한다.
            with open(get_text_path(), encoding="utf-8-sig", newline="") as file:
                for row in csv.DictReader(file):
                    key, text = row.get("key"), row.get("text")

                    if key and text:
                        texts.setdefault(key, []).append(text.replace("\\n", "\n"))
        except (OSError, UnicodeDecodeError, csv.Error) as error:
            KLOG_ERROR("텍스트 파일 읽기 실패: %s", error)
            return False

        cls._texts = texts
        return True

    # 같은 key가 여러 줄이면 그중 하나를 무작위로 고른다. values는 문구의 {이름} 자리에 들어간다.
    @classmethod
    def get(cls, key: str, /, **values: object) -> str:
        # 문구가 없거나 잘못됐다고 알림까지 막히지 않게 key나 원문을 그대로 보낸다.
        if key not in cls._texts:
            KLOG_ERROR("text.csv에 없는 key: %s", key)
            return key

        template = random.choice(cls._texts[key])

        try:
            return template.format(**{name: cls._escape(str(value)) for name, value in values.items()})
        except (LookupError, ValueError, AttributeError) as error:
            KLOG_ERROR("텍스트의 {} 표시가 잘못됨 (%s): %r", key, error)
            return template

    # 사용자 입력이 Slack에서 @channel 멘션이나 링크로 동작하지 않게 한다.
    @staticmethod
    def _escape(text: str) -> str:
        return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
