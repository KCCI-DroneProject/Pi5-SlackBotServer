from Command.KICommand import KCommandContext, KICommand
from Manager.KDataManager import KDataManager
from System.KDefine import CI_MAX_FIELD_BYTES, MAX_CHANNEL_PROJECTS
from Utils.KText import KText


class KAddCommand(KICommand):
    name = "add"
    usage = "add <프로젝트>"
    description = "HELP_ADD"

    def execute(self, context: KCommandContext) -> str:
        data_manager = KDataManager.get_instance()
        project = context.argument

        if not project:
            return KText.get("NEED_PROJECT", usage=self.get_full_usage())

        if len(project.encode("utf-8", errors="replace")) > CI_MAX_FIELD_BYTES:
            return KText.get("ADD_TOO_LONG")

        if data_manager.config.slack_default_channel:
            return KText.get("ADD_DEFAULT_CHANNEL")

        if len(data_manager.get_channel_projects(context.channel_id)) >= MAX_CHANNEL_PROJECTS:
            return KText.get("ADD_TOO_MANY", limit=MAX_CHANNEL_PROJECTS)

        if not data_manager.add_channel_project(context.channel_id, project):
            return KText.get("ADD_DUPLICATE", project=project)

        return KText.get("ADD_DONE", project=project)
