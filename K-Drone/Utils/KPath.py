import shutil
from pathlib import Path


def get_project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def get_config_path() -> Path:
    return get_project_root() / "Config" / "config.json"


def get_channels_path() -> Path:
    return get_project_root() / "Config" / "channels.json"


def get_reminders_path() -> Path:
    return get_project_root() / "Config" / "reminders.json"


def get_log_path() -> Path:
    return get_project_root() / "Logs" / "KDrone.log"


def get_text_path() -> Path:
    return get_project_root() / "Res" / "Text" / "text.csv"


def get_image_path() -> Path:
    return get_project_root() / "Res" / "Text" / "image.csv"


def get_emoji_dir() -> Path:
    return get_project_root() / "Res" / "Emoji"


def get_prompt_path() -> Path:
    return get_project_root() / "Res" / "Prompt" / "GEMINI.md"


# 실행 환경에 따라 PATH에 ~/.local/bin이 없을 수 있어, 못 찾으면 기본 설치 위치를 쓴다.
def get_agy_path() -> Path:
    return Path(shutil.which("agy") or Path.home() / ".local" / "bin" / "agy")


# agy가 만든 파일이 남는 작업 폴더. Docker에서는 HOME이 볼륨(Config/home)이라 다시 빌드해도 남는다.
def get_gemini_work_path() -> Path:
    return Path.home() / "gemini-work"
