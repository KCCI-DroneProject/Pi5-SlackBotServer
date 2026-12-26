from Utils.KCmd import K_COMMAND, KCmd, KCmdContext
from Utils.KText import KText


@K_COMMAND("help")
def show_help(context: KCmdContext) -> str:
    lines = [KText.get("HELP_HEADER")]
    lines.extend(
        KText.get("HELP_ITEM", usage=item.get_usage(), description=KText.get(item.get_help_key()))
        for item in KCmd.items.values()
    )
    return "\n".join(lines)
