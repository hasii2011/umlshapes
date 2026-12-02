
from typing import cast
from typing import Optional
from typing import TYPE_CHECKING

from logging import Logger
from logging import getLogger

from umlshapes.UmlDiagram import UmlDiagram
from umlshapes.commands.BaseSDCommand import BaseSDCommand
from umlshapes.pubsubengine.IUmlPubSubEngine import IUmlPubSubEngine
from umlshapes.sd.UmlSDMessage import UmlSDMessage
from umlshapes.sd.UmlSDMessageLabel import UmlSDMessageLabel

if TYPE_CHECKING:
    from umlshapes.frames.UmlFrame import UmlFrame
    from umlshapes.sd.UmlSDLifeLine import UmlSDLifeLine


class DeleteSDMessageCommand(BaseSDCommand):
    """
    Command to delete and restore an UmlSDMessage in a sequence diagram.
    """

    def __init__(self, partialName: str, umlSDMessage: UmlSDMessage, umlPubSubEngine: IUmlPubSubEngine):

        self.logger: Logger = getLogger(__name__)

        self._umlSDMessage:    UmlSDMessage     = umlSDMessage
        self._umlPubSubEngine: IUmlPubSubEngine = umlPubSubEngine
        self._umlFrame:        'UmlFrame'       = umlSDMessage.umlFrame

        self._fromLifeLine: Optional['UmlSDLifeLine'] = cast(Optional['UmlSDLifeLine'], umlSDMessage.GetFrom())
        self._toLifeLine:   Optional['UmlSDLifeLine'] = cast(Optional['UmlSDLifeLine'], umlSDMessage.GetTo())

        super().__init__(commandName=f'{partialName}-{self.timeStamp}')

    def Do(self) -> bool:
        """
        Delete the SD message from the diagram and lifelines.
        """
        umlDiagram: UmlDiagram = self._umlFrame.umlDiagram

        self._umlSDMessage.selected = False

        messageLabel: UmlSDMessageLabel = self._umlSDMessage.messageLabel
        messageLabel.Select(False)
        umlDiagram.RemoveShape(messageLabel)
        messageLabel.Show(False)

        if self._fromLifeLine is not None and self._umlSDMessage in self._fromLifeLine.GetLines():
            self._fromLifeLine.GetLines().remove(self._umlSDMessage)

        if self._toLifeLine is not None and self._umlSDMessage in self._toLifeLine.GetLines():
            self._toLifeLine.GetLines().remove(self._umlSDMessage)

        umlDiagram.RemoveShape(self._umlSDMessage)
        self._umlSDMessage.Show(False)

        self._umlFrame.refresh()
        return True

    def Undo(self) -> bool:
        """
        Restore the SD message to the diagram and lifelines.
        """
        umlDiagram: UmlDiagram = self._umlFrame.umlDiagram

        if self._fromLifeLine is not None:
            self._umlSDMessage.SetFrom(self._fromLifeLine)
            if self._umlSDMessage not in self._fromLifeLine.GetLines():
                self._fromLifeLine.GetLines().append(self._umlSDMessage)

        if self._toLifeLine is not None:
            self._umlSDMessage.SetTo(self._toLifeLine)
            if self._umlSDMessage not in self._toLifeLine.GetLines():
                self._toLifeLine.GetLines().append(self._umlSDMessage)

        umlDiagram.AddShape(self._umlSDMessage)
        self._umlSDMessage.Show(True)

        messageLabel: UmlSDMessageLabel = self._umlSDMessage.messageLabel
        umlDiagram.AddShape(messageLabel)
        messageLabel.Show(True)

        self._umlFrame.refresh()
        return True
