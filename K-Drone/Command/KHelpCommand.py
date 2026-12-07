from collections.abc import Mapping

from Command.KICommand import KCommandContext, KICommand
from Utils.KText import KText


class KHelpCommand(KICommand):
    name = "help"
    usage = "help"
    description = "HELP_HELP"

    def __init__(self, commands: Mapping[str, KICommand]):
        self.commands = commands

    def execute(self, context: KCommandContext) -> str:
        lines = [KText.get("HELP_HEADER")]
        lines.extend(
            KText.get("HELP_ITEM", usage=command.get_full_usage(), description=KText.get(command.description))
            for command in self.commands.values()
        )
        return "\n".join(lines)
