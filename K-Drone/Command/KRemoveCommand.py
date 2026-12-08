from Command.KICommand import KCommandContext, KICommand
from Manager.KDataManager import KDataManager
from Utils.KText import KText


class KRemoveCommand(KICommand):
    name = "remove"
    description = "HELP_REMOVE"

    def execute(self, context: KCommandContext) -> str:
        if not KDataManager.get_instance().remove_channel(context.channel_id):
            return KText.get("REMOVE_NOT_FOUND")

        return KText.get("REMOVE_DONE")
