from Command.KICommand import KCommandContext, KICommand
from Manager.KDataManager import KDataManager
from System.KDefine import SLACK_COMMAND
from Utils.KText import KText


class KListCommand(KICommand):
    name = "list"
    description = "HELP_LIST"

    def execute(self, context: KCommandContext) -> str:
        channels = KDataManager.get_instance().get_channels()

        if not channels:
            return KText.get("LIST_EMPTY", command=SLACK_COMMAND)

        lines = [KText.get("LIST_HEADER")]
        lines.extend(KText.get("LIST_ITEM", channel=channel_id) for channel_id in sorted(channels))
        return "\n".join(lines)
