
from typing import Optional

from logging import Logger
from logging import getLogger

from umlshapes.UmlDiagram import UmlDiagram
from umlshapes.commands.BaseSDCommand import BaseSDCommand
from umlshapes.frames.SequenceDiagramFrame import SequenceDiagramFrame
from umlshapes.pubsubengine.IUmlPubSubEngine import IUmlPubSubEngine
from umlshapes.sd.UmlSDExecution import UmlSDExecution
from umlshapes.sd.UmlSDLifeLine import UmlSDLifeLine
from umlshapes.sd.UmlSDMessage import UmlSDMessage
from umlshapes.sd.UmlSDMessageLabel import UmlSDMessageLabel
from umlshapes.sd.eventhandlers.UmlSDMessageEventHandler import UmlSDMessageEventHandler


class CreateSDMessageCommand(BaseSDCommand):
    """
    Command to add, wire, undo, and redo an UmlSDMessage (and optional
    auto-generated UmlSDExecution) on a SequenceDiagramFrame.
    """

    def __init__(
        self,
        umlFrame:         SequenceDiagramFrame,
        umlSDMessage:     UmlSDMessage,
        umlPubSubEngine:  IUmlPubSubEngine,
        fromLifeLine:     Optional[UmlSDLifeLine] = None,
        toLifeLine:       Optional[UmlSDLifeLine] = None,
        createdExecution: Optional[UmlSDExecution] = None,
        partialName:      str = 'Create SDMessage'
    ):
        self.logger: Logger = getLogger(__name__)

        self._umlFrame:         SequenceDiagramFrame     = umlFrame
        self._umlSDMessage:     UmlSDMessage             = umlSDMessage
        self._umlPubSubEngine:  IUmlPubSubEngine         = umlPubSubEngine
        self._fromLifeLine:     Optional[UmlSDLifeLine]  = fromLifeLine
        self._toLifeLine:       Optional[UmlSDLifeLine]  = toLifeLine
        self._createdExecution: Optional[UmlSDExecution] = createdExecution

        super().__init__(commandName=f'{partialName}-{self.timeStamp}')

    @property
    def umlSDMessage(self) -> UmlSDMessage:
        return self._umlSDMessage

    def Do(self) -> bool:
        """
        Add the SD message, label, lifeline attachments, and optional execution to the diagram.
        """
        if self._fromLifeLine is not None:
            self._umlSDMessage.SetFrom(self._fromLifeLine)
            if self._umlSDMessage not in self._fromLifeLine.GetLines():
                self._fromLifeLine.GetLines().append(self._umlSDMessage)

        if self._toLifeLine is not None:
            self._umlSDMessage.SetTo(self._toLifeLine)
            if self._umlSDMessage not in self._toLifeLine.GetLines():
                self._toLifeLine.GetLines().append(self._umlSDMessage)

        if self._createdExecution is not None:
            self._createdExecution.lifeLine.addExecution(execution=self._createdExecution)
            self._umlSDMessage.execution = self._createdExecution

        umlDiagram: UmlDiagram = self._umlFrame.umlDiagram
        if self._umlSDMessage not in umlDiagram.GetShapeList():
            umlDiagram.AddShape(self._umlSDMessage)
        self._umlSDMessage.Show(True)

        messageLabel: UmlSDMessageLabel = self._umlSDMessage.messageLabel
        if messageLabel not in umlDiagram.GetShapeList():
            umlDiagram.AddShape(messageLabel)
        messageLabel.Show(True)

        if not isinstance(self._umlSDMessage.GetEventHandler(), UmlSDMessageEventHandler):
            eventHandler: UmlSDMessageEventHandler = UmlSDMessageEventHandler(
                umlSDMessage=self._umlSDMessage,
                previousEventHandler=self._umlSDMessage.GetEventHandler()
            )
            eventHandler.umlPubSubEngine = self._umlPubSubEngine
            self._umlSDMessage.SetEventHandler(eventHandler)

        self._umlFrame.moveShapeToFront(self._umlSDMessage)
        self._umlFrame.refresh()
        self._umlFrame.frameModified = True
        self.logger.info(f'Created SDMessage {self._umlSDMessage.sdMessage.message}')
        return True

    def Undo(self) -> bool:
        """
        Remove the SD message, label, lifeline attachments, and optional execution from the diagram.
        """
        umlDiagram: UmlDiagram = self._umlFrame.umlDiagram

        self._umlSDMessage.selected = False

        messageLabel: UmlSDMessageLabel = self._umlSDMessage.messageLabel
        messageLabel.Select(False)
        if messageLabel in umlDiagram.GetShapeList():
            umlDiagram.RemoveShape(messageLabel)
        messageLabel.Show(False)

        if self._fromLifeLine is not None and self._umlSDMessage in self._fromLifeLine.GetLines():
            self._fromLifeLine.GetLines().remove(self._umlSDMessage)

        if self._toLifeLine is not None and self._umlSDMessage in self._toLifeLine.GetLines():
            self._toLifeLine.GetLines().remove(self._umlSDMessage)

        if self._umlSDMessage in umlDiagram.GetShapeList():
            umlDiagram.RemoveShape(self._umlSDMessage)
        self._umlSDMessage.Show(False)

        if self._createdExecution is not None:
            self._createdExecution.selected = False
            self._createdExecution.Show(False)
            self._createdExecution.lifeLine.removeExecution(execution=self._createdExecution)

        self._umlFrame.refresh()
        self._umlFrame.frameModified = True
        self.logger.info(f'Undo created SDMessage {self._umlSDMessage.sdMessage.message}')
        return True
