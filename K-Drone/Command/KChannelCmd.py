from Manager.KDataManager import KDataManager
from System.KDefine import SLACK_COMMAND
from Utils.KCmd import K_COMMAND, KCmdContext
from Utils.KText import KText


@K_COMMAND("add")
def add_channel(context: KCmdContext) -> str:
    data_manager = KDataManager.get_instance()

    if data_manager.config.slack_default_channel:
        return KText.get("ADD_DEFAULT_CHANNEL")

    if not data_manager.add_channel(context.channel_id):
        return KText.get("ADD_DUPLICATE")

    return KText.get("ADD_DONE")


@K_COMMAND("remove")
def remove_channel(context: KCmdContext) -> str:
    if not KDataManager.get_instance().remove_channel(context.channel_id):
        return KText.get("REMOVE_NOT_FOUND")

    return KText.get("REMOVE_DONE")


@K_COMMAND("list")
def list_channels(context: KCmdContext) -> str:
    channels = KDataManager.get_instance().get_channels()

    if not channels:
        return KText.get("LIST_EMPTY", command=SLACK_COMMAND)

    lines = [KText.get("LIST_HEADER")]
    lines.extend(KText.get("LIST_ITEM", channel=channel_id) for channel_id in sorted(channels))
    return "\n".join(lines)
