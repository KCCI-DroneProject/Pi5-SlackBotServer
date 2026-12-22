from slack_sdk.errors import SlackApiError


# 종료 신호를 받으면 일으켜 serve_forever()를 빠져나온다.
class KStopRequested(Exception):
    pass


# 메시지는 그대로 400 응답 본문이 된다.
class KCiEventError(ValueError):
    pass


class KGeminiError(Exception):
    pass


# Slack이 거절한 요청이면 오류 코드(missing_scope 등)만 남긴다.
def get_slack_error_text(error: Exception) -> str:
    if isinstance(error, SlackApiError):
        return str(error.response.get("error"))

    return str(error)
