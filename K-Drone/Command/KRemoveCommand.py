from Command.KICommand import KCommandContext, KICommand
from Manager.KDataManager import KDataManager
from System.KDefine import SLACK_COMMAND
from Utils.KText import KText


class KRemoveCommand(KICommand):
    name = "remove"
    usage = "remove <프로젝트>"
    description = "HELP_REMOVE"

    def execute(self, context: KCommandContext) -> str:
        data_manager = KDataManager.get_instance()
        project = context.argument

        if not project:
            return KText.get("NEED_PROJECT", usage=self.get_full_usage())

        if not data_manager.remove_channel_project(context.channel_id, project):
            return KText.get("REMOVE_NOT_FOUND", project=project, command=SLACK_COMMAND)

        reply = KText.get("REMOVE_DONE", project=project)

        if not data_manager.get_channel_projects(context.channel_id):
            reply += "\n" + KText.get("REMOVE_LAST")

        return reply
