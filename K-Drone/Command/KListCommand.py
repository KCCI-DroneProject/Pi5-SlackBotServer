from Command.KICommand import KCommandContext, KICommand
from Manager.KDataManager import KDataManager
from System.KDefine import SLACK_COMMAND
from Utils.KText import KText


class KListCommand(KICommand):
    name = "list"
    description = "HELP_LIST"

    def execute(self, context: KCommandContext) -> str:
        projects = KDataManager.get_instance().get_channel_projects(context.channel_id)

        if not projects:
            return KText.get("LIST_EMPTY", command=SLACK_COMMAND)

        lines = [KText.get("LIST_HEADER")]
        lines.extend(KText.get("LIST_ITEM", project=project) for project in projects)
        return "\n".join(lines)
