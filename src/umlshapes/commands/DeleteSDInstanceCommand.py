
from typing import List
from typing import TYPE_CHECKING

from logging import Logger
from logging import getLogger

from datetime import datetime

from wx import Command

from umlshapes.UmlDiagram import UmlDiagram
from umlshapes.commands.DeleteSDMessageCommand import DeleteSDMessageCommand
from umlshapes.pubsubengine.IUmlPubSubEngine import IUmlPubSubEngine
from umlshapes.sd.UmlSDExecution import UmlSDExecution
from umlshapes.sd.UmlSDInstance import UmlSDInstance
from umlshapes.sd.UmlSDLifeLine import UmlSDLifeLine
from umlshapes.sd.UmlSDMessage import UmlSDMessage

if TYPE_CHECKING:
    from umlshapes.frames.UmlFrame import UmlFrame


class DeleteSDInstanceCommand(Command):
    """
    Command to delete and restore an UmlSDInstance along with any connected
    UmlSDExecution and UmlSDMessage shapes in a sequence diagram.
    """

    def __init__(self, partialName: str, umlSDInstance: UmlSDInstance, umlPubSubEngine: IUmlPubSubEngine):

        self.logger: Logger = getLogger(__name__)

        self._umlSDInstance:   UmlSDInstance    = umlSDInstance
        self._umlPubSubEngine: IUmlPubSubEngine = umlPubSubEngine
        self._umlFrame:        'UmlFrame'       = umlSDInstance.umlFrame
        self._lifeLine:        UmlSDLifeLine    = umlSDInstance.umlSDLifeLine

        self._executions: List[UmlSDExecution] = list(self._lifeLine.executions)
        self._messageCommands: List[DeleteSDMessageCommand] = self._buildConnectedMessageCommands(
            partialName=partialName
        )

        self._name: str = f'{partialName}{self.timeStamp}'
        super().__init__(canUndo=True, name=self._name)

    @property
    def timeStamp(self) -> int:
        dt: datetime = datetime.now()
        return dt.microsecond

    def GetName(self) -> str:
        return self._name

    def CanUndo(self) -> bool:
        return True

    def Do(self) -> bool:
        """
        Delete connected messages, executions, and the UmlSDInstance from the diagram.
        """
        for messageCommand in self._messageCommands:
            messageCommand.Do()

        for execution in self._executions:
            execution.selected = False
            execution.Show(False)
            self._lifeLine.removeExecution(execution=execution)

        umlDiagram: UmlDiagram = self._umlFrame.umlDiagram
        self._umlSDInstance.selected = False
        umlDiagram.RemoveShape(self._umlSDInstance)
        self._umlSDInstance.Show(False)

        self._umlFrame.refresh()
        self.logger.info(f'Deleted SDInstance {self._umlSDInstance.id}')
        return True

    def Undo(self) -> bool:
        """
        Restore the UmlSDInstance, its executions, and connected messages to the diagram.
        """
        umlDiagram: UmlDiagram = self._umlFrame.umlDiagram
        umlDiagram.AddShape(self._umlSDInstance)
        self._umlSDInstance.Show(True)

        for execution in self._executions:
            self._lifeLine.addExecution(execution=execution)

        for messageCommand in reversed(self._messageCommands):
            messageCommand.Undo()

        self._umlFrame.refresh()
        self.logger.info(f'Restored SDInstance {self._umlSDInstance.id}')
        return True

    def _buildConnectedMessageCommands(self, partialName: str) -> List[DeleteSDMessageCommand]:
        seenMessages: List[UmlSDMessage] = []
        commands: List[DeleteSDMessageCommand] = []
        for line in list(self._lifeLine.GetLines()):
            if isinstance(line, UmlSDMessage) and line not in seenMessages:
                seenMessages.append(line)
                commands.append(
                    DeleteSDMessageCommand(
                        partialName=partialName,
                        umlSDMessage=line,
                        umlPubSubEngine=self._umlPubSubEngine
                    )
                )
        return commands
