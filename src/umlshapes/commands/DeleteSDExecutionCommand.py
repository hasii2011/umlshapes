
from typing import List
from typing import cast

from logging import Logger
from logging import getLogger

from umlshapes.commands.BaseSDCommand import BaseSDCommand
from umlshapes.frames.SequenceDiagramFrame import SequenceDiagramFrame

from umlshapes.pubsubengine.IUmlPubSubEngine import IUmlPubSubEngine

from umlshapes.sd.UmlSDExecution import UmlSDExecution
from umlshapes.sd.UmlSDLifeLine import UmlSDLifeLine
from umlshapes.sd.UmlSDMessage import UmlSDMessage


class DeleteSDExecutionCommand(BaseSDCommand):
    """
    Command to delete and restore an UmlSDExecution bar on an UmlSDLifeLine.
    """

    def __init__(self, partialName: str, umlSDExecution: UmlSDExecution, umlPubSubEngine: IUmlPubSubEngine):

        self.logger: Logger = getLogger(__name__)

        self._umlSDExecution:  UmlSDExecution       = umlSDExecution
        self._umlPubSubEngine: IUmlPubSubEngine     = umlPubSubEngine
        self._lifeLine:        UmlSDLifeLine        = umlSDExecution.lifeLine
        self._umlFrame:        SequenceDiagramFrame = self._lifeLine.umlFrame
        self._linkedMessages:  List[UmlSDMessage]   = self._findLinkedMessages()

        super().__init__(commandName=f'{partialName}{self.timeStamp}')

    def Do(self) -> bool:
        """
        Remove the execution bar from its owning lifeline and the diagram.
        """
        self._umlSDExecution.selected = False
        self._umlSDExecution.Show(False)
        self._lifeLine.removeExecution(execution=self._umlSDExecution)

        for message in self._linkedMessages:
            message.execution = cast(UmlSDExecution, None)  # noqa

        if self._umlFrame is not None:
            self._umlFrame.refresh()
        self.logger.info(f'Deleted {self._umlSDExecution}')
        return True

    def Undo(self) -> bool:
        """
        Restore the execution bar to its owning lifeline and the diagram.
        """
        self._lifeLine.addExecution(execution=self._umlSDExecution)

        for message in self._linkedMessages:
            message.execution = self._umlSDExecution

        if self._umlFrame is not None:
            self._umlFrame.refresh()
        self.logger.info(f'Restored {self._umlSDExecution}')
        return True

    def _findLinkedMessages(self) -> List[UmlSDMessage]:
        linked: List[UmlSDMessage] = []
        for line in list(self._lifeLine.GetLines()):
            if isinstance(line, UmlSDMessage) and line.execution is self._umlSDExecution:
                if line not in linked:
                    linked.append(line)
        return linked
