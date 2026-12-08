import csv
import random
from pathlib import Path
from typing import ClassVar

from System.KDefine import EMOJI_CANDIDATE_COUNT, EMOJI_EXTENSIONS, EMOJI_PATTERN
from Utils.KCsv import read_csv
from Utils.KLogger import KLOG_ERROR
from Utils.KPath import get_emoji_dir, get_image_path


# 이미지 이름은 Res/Emoji의 파일 이름에서 확장자를 뺀 것이다.
class KEmoji:
    _descriptions: ClassVar[dict[str, str]] = {}

    # KDataManager.init()에서 한 번 부른다.
    @classmethod
    def load(cls) -> bool:
        try:
            cls._descriptions = {row["image"]: row["description"] for row in read_csv(get_image_path())}
        except (OSError, UnicodeDecodeError, csv.Error, KeyError) as error:
            KLOG_ERROR("이미지 목록 파일 읽기 실패: %r", error)
            return False

        return True

    # 제미나이가 고를 수 없을 때 쓴다. 이미지가 하나도 없으면 빈 글자다.
    @classmethod
    def get_random(cls) -> str:
        return random.choice(list(cls._get_paths()) or [""])

    # 제미나이에게 보여줄 목록. 부를 때마다 무작위로 뽑는다. image.csv에 없는 이미지도 이름만 보고 고를 수 있게 넣는다.
    @classmethod
    def get_catalog(cls) -> str:
        names = list(cls._get_paths())
        candidates = random.sample(names, min(EMOJI_CANDIDATE_COUNT, len(names)))
        return "\n".join(f"- {name}: {cls._descriptions.get(name, '')}" for name in candidates)

    # 제미나이가 고른 이름으로 폴더 밖 파일을 올리지 못하게 목록에 있는 이름만 찾는다.
    @classmethod
    def find(cls, name: str) -> Path | None:
        return cls._get_paths().get(name)

    # 글에 적힌 [에모지:이름]에서 이름을 꺼낸다. 여러 개면 마지막 것, 없으면 빈 글자다.
    @staticmethod
    def parse_name(text: str) -> str:
        names: list[str] = EMOJI_PATTERN.findall(text)

        if not names:
            return ""

        return names[-1].strip()

    # 글에서 [에모지:이름]을 지운다.
    @staticmethod
    def remove_tag(text: str) -> str:
        return EMOJI_PATTERN.sub("", text).strip()

    # {이미지 이름: 파일 경로}. 폴더를 매번 읽으므로 파일을 넣으면 바로 쓸 수 있다.
    @staticmethod
    def _get_paths() -> dict[str, Path]:
        return {path.stem: path for path in sorted(get_emoji_dir().glob("*")) if path.suffix.lower() in EMOJI_EXTENSIONS}
