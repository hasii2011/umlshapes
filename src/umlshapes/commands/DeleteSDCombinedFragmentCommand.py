
from typing import List
from typing import TYPE_CHECKING

from logging import Logger
from logging import getLogger

from wx.lib.ogl import Shape

from umlshapes.UmlDiagram import UmlDiagram
from umlshapes.commands.BaseSDCommand import BaseSDCommand
from umlshapes.pubsubengine.IUmlPubSubEngine import IUmlPubSubEngine
from umlshapes.sd.UmlSDCombinedFragment import UmlSDCombinedFragment

if TYPE_CHECKING:
    from umlshapes.frames.UmlFrame import UmlFrame


class DeleteSDCombinedFragmentCommand(BaseSDCommand):
    """
    Command to delete and restore an UmlSDCombinedFragment in a sequence diagram.
    """

    def __init__(self, partialName: str, umlSDCombinedFragment: UmlSDCombinedFragment, umlPubSubEngine: IUmlPubSubEngine):
        self.logger: Logger = getLogger(__name__)

        self._umlSDCombinedFragment: UmlSDCombinedFragment = umlSDCombinedFragment
        self._umlPubSubEngine:       IUmlPubSubEngine      = umlPubSubEngine
        self._umlFrame:              'UmlFrame'            = umlSDCombinedFragment.umlFrame

        super().__init__(commandName=f'{partialName}{self.timeStamp}')

    def Do(self) -> bool:
        """
        Remove the combined fragment from the sequence diagram canvas.
        """
        umlDiagram: UmlDiagram = self._umlFrame.umlDiagram
        self._umlSDCombinedFragment.selected = False
        umlDiagram.RemoveShape(self._umlSDCombinedFragment)
        self._umlSDCombinedFragment.Show(False)

        self._umlFrame.refresh()
        self.logger.info(f'Deleted {self._umlSDCombinedFragment}')
        return True

    def Undo(self) -> bool:
        """
        Restore the combined fragment to the sequence diagram canvas behind participant lifelines.
        """
        umlDiagram: UmlDiagram = self._umlFrame.umlDiagram
        umlDiagram.AddShape(self._umlSDCombinedFragment)
        self._umlSDCombinedFragment.Show(True)
        self._positionBehindLifelines(fragment=self._umlSDCombinedFragment)

        self._umlFrame.refresh()
        self.logger.info(f'Restored {self._umlSDCombinedFragment}')
        return True

    def _positionBehindLifelines(self, fragment: UmlSDCombinedFragment):
        """
        Place the combined fragment immediately after any existing combined
        fragments and before participant lifelines/messages in Z-order.
        """
        shapesToMove: List[Shape] = [fragment]
        shapesToMove.extend(fragment.GetChildren())
        remainingShapes: List[Shape] = []
        for existingShape in list(self._umlFrame.umlDiagram.shapes):
            if existingShape not in shapesToMove:
                remainingShapes.append(existingShape)

        insertIndex: int = 0
        for index, existingShape in enumerate(remainingShapes):
            if isinstance(existingShape, UmlSDCombinedFragment):
                insertIndex = index + 1

        orderedShapes: List[Shape] = (
            remainingShapes[:insertIndex]
            + shapesToMove
            + remainingShapes[insertIndex:]
        )
        self._umlFrame.umlDiagram.shapes = orderedShapes
