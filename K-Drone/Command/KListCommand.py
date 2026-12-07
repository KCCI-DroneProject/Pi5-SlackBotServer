from Command.KICommand import KCommandContext, KICommand
from Manager.KDataManager import KDataManager
from Utils.KText import KText


class KListCommand(KICommand):
    name = "list"
    usage = "list"
    description = "HELP_LIST"

    def execute(self, context: KCommandContext) -> str:
        projects = KDataManager.get_instance().get_channel_projects(context.channel_id)

        if not projects:
            return KText.get("LIST_EMPTY")

        lines = [KText.get("LIST_HEADER")]
        lines.extend(KText.get("LIST_ITEM", project=project) for project in projects)
        return "\n".join(lines)
