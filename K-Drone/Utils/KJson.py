import json
import os
from pathlib import Path


# 쓰는 도중에 꺼져도 기존 파일이 깨지지 않게 임시 파일에 쓴 뒤 바꾼다. 실패하면 OSError가 난다.
def write_json(path: Path, data: object) -> None:
    temporary_path = path.with_suffix(".tmp")

    with open(temporary_path, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=4, ensure_ascii=False)
        file.write("\n")
        file.flush()
        os.fsync(file.fileno())

    os.replace(temporary_path, path)
