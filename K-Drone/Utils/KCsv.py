import csv
from pathlib import Path


# 줄마다 {열 이름: 값}으로 읽는다. 빠진 칸은 빈 글자다.
def read_csv(path: Path) -> list[dict[str, str]]:
    # utf-8-sig: 엑셀에서 저장하면 파일 앞에 붙는 BOM을 무시한다.
    with open(path, encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file, restval=""))
