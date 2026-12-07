from pathlib import Path


def get_project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def get_config_path() -> Path:
    return get_project_root() / "Config" / "config.json"


def get_channels_path() -> Path:
    return get_project_root() / "Config" / "channels.json"


def get_text_path() -> Path:
    return get_project_root() / "Res" / "Text" / "text.csv"
