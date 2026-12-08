"""KLogger: 팀 공통 로그 함수(KLOG_*)를 Python logging에 연결한다.

STM, ESP, C++ 프로젝트와 같은 이름을 쓰기 위해 함수 이름 규칙(snake_case)의 예외로 대문자를 쓴다.
메시지는 printf 형식으로 넘긴다. 예: KLOG_INFO("포트 %d 열림", port)
"""

import logging
from logging.handlers import TimedRotatingFileHandler

from System.KDefine import LOG_KEEP_DAYS
from Utils.KPath import get_log_path

LOGGER_NAME = "KDrone"
LOG_FORMAT = "%(asctime)s [%(levelname)s] %(filename)s:%(lineno)d: %(message)s"
# 로그 위치를 KLOG_* 함수 내부가 아니라 KLOG_*를 부른 곳으로 남긴다.
CALLER_STACK_LEVEL = 2

_klogger = logging.getLogger(LOGGER_NAME)


def init_klogger(level: int = logging.INFO) -> None:
    """프로그램 시작 시 한 번 부른다. 라이브러리(slack_sdk 등)의 로그도 같은 형식으로 나온다."""
    logging.addLevelName(logging.WARNING, "WARN")
    logging.basicConfig(level=level, format=LOG_FORMAT)

    try:
        log_path = get_log_path()
        log_path.parent.mkdir(exist_ok=True)
        # 자정이 지나면 지난 로그를 KDrone.log.2026-12-08처럼 날짜를 붙여 옮긴다.
        file_handler = TimedRotatingFileHandler(log_path, when="midnight", backupCount=LOG_KEEP_DAYS, encoding="utf-8")
    except OSError as error:
        # 로그 파일 때문에 봇이 멈추지 않게 콘솔 로그만으로 계속한다.
        KLOG_WARN("로그 파일을 열지 못해 콘솔에만 남깁니다: %s", error)
        return

    file_handler.setFormatter(logging.Formatter(LOG_FORMAT))
    logging.getLogger().addHandler(file_handler)


def KLOG_DEBUG(message: str, *args: object) -> None:
    _klogger.debug(message, *args, stacklevel=CALLER_STACK_LEVEL)


def KLOG_INFO(message: str, *args: object) -> None:
    _klogger.info(message, *args, stacklevel=CALLER_STACK_LEVEL)


def KLOG_WARN(message: str, *args: object) -> None:
    _klogger.warning(message, *args, stacklevel=CALLER_STACK_LEVEL)


def KLOG_ERROR(message: str, *args: object, exc_info: bool = False) -> None:
    """exc_info=True면 처리 중인 예외의 트레이스백도 함께 남긴다. (except 블록 안에서 사용)"""
    _klogger.error(message, *args, exc_info=exc_info, stacklevel=CALLER_STACK_LEVEL)
