from Command.KICommand import KCommandContext, KICommand
from Manager.KDataManager import KDataManager
from Utils.KText import KText


class KAddCommand(KICommand):
    name = "add"
    description = "HELP_ADD"

    def execute(self, context: KCommandContext) -> str:
        data_manager = KDataManager.get_instance()

        if data_manager.config.slack_default_channel:
            return KText.get("ADD_DEFAULT_CHANNEL")

        if not data_manager.add_channel(context.channel_id):
            return KText.get("ADD_DUPLICATE")

        return KText.get("ADD_DONE")
