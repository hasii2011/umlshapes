
from datetime import datetime

from wx import Command


class BaseSDCommand(Command):
    """
    Base wx.Command for Sequence Diagram commands providing timestamped naming,
    GetName, and CanUndo.
    """

    def __init__(self, commandName: str):
        self._name: str = commandName
        super().__init__(canUndo=True, name=self._name)

    @property
    def timeStamp(self) -> int:
        dt: datetime = datetime.now()
        return dt.microsecond

    def GetName(self) -> str:
        return self._name

    def CanUndo(self) -> bool:
        return True
