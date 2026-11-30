from datetime import datetime
from logging import Logger
from logging import getLogger
from typing import List
from typing import Optional

from wx import Command
from wx import ID_OK
from wx.lib.ogl import Shape

from umlshapes.dialogs.DlgEditCombinedFragment import DlgEditCombinedFragment
from umlshapes.frames.SequenceDiagramFrame import SequenceDiagramFrame
from umlshapes.sd.SDFragmentOperator import SDFragmentOperator
from umlshapes.sd.SDInteractionOperand import SDInteractionOperand
from umlshapes.sd.SDInteractionOperand import SDInteractionOperands
from umlshapes.sd.SDLayoutEngine import SDLayoutEngine
from umlshapes.sd.UmlSDCombinedFragment import UmlSDCombinedFragment
from umlshapes.sd.UmlSDInstance import UmlSDInstance
from umlshapes.types.UmlPosition import UmlPosition

DEFAULT_FRAGMENT_WIDTH:         int = 220
DEFAULT_SINGLE_OPERAND_HEIGHT:  int = 120
DEFAULT_MULTI_OPERAND_HEIGHT:   int = 150
MIN_OPERAND_COMPARTMENT_HEIGHT: int = 60

DEFAULT_CONDITION_GUARD: str = 'condition'
DEFAULT_ELSE_GUARD:      str = 'else'


class CommandCreateSDCombinedFragment(Command):
    """
    Command to create, configure via DlgEditCombinedFragment, and place an
    UmlSDCombinedFragment on a SequenceDiagramFrame. Supports Undo and Redo.
    """

    def __init__(
        self,
        umlFrame: SequenceDiagramFrame,
        umlPosition: UmlPosition,
        operator: SDFragmentOperator
    ):
        """
        Args:
            umlFrame:    The sequence diagram frame canvas
            umlPosition: Position clicked by the user
            operator:    Initial fragment operator (e.g. LOOP, ALT, OPT)
        """
        self._uniqueId: int = self.timeStamp
        name: str = f'Create SDCombinedFragment-{operator.value}-{self._uniqueId}'
        super().__init__(canUndo=True, name=name)

        self.logger: Logger = getLogger(__name__)

        self._umlFrame:        SequenceDiagramFrame            = umlFrame
        self._umlPosition:     UmlPosition                     = umlPosition
        self._operator:        SDFragmentOperator              = operator
        self._operands:        SDInteractionOperands           = self._buildDefaultOperands(operator=operator)
        self._dialogConfirmed: bool                            = False
        self._fragment:        Optional[UmlSDCombinedFragment] = None

    @property
    def timeStamp(self) -> int:
        dt: datetime = datetime.now()
        return dt.microsecond

    @property
    def fragment(self) -> Optional[UmlSDCombinedFragment]:
        return self._fragment

    def Do(self) -> bool:
        """
        Open DlgEditCombinedFragment on initial execution and place the fragment
        on the sequence diagram canvas behind participant lifelines so lifelines
        inside the fragment remain directly clickable. Re-adds directly on Redo.
        """
        if self._dialogConfirmed is False:
            confirmed: bool = self._promptForFragmentConfiguration()
            if confirmed is False:
                return False
            self._dialogConfirmed = True

        fragment: UmlSDCombinedFragment
        if self._fragment is None:
            fragment = self._instantiateFragment()
            self._fragment = fragment
        else:
            fragment = self._fragment

        self._umlFrame.umlDiagram.AddShape(fragment)
        fragment.umlFrame = self._umlFrame
        fragment.Show(True)
        self._positionBehindLifelines(fragment=fragment)
        self._umlFrame.refresh()

        self.logger.info(f'Placed {fragment} on frame {self._umlFrame.id}')
        return True

    def Undo(self) -> bool:
        """
        Remove the combined fragment from the sequence diagram canvas.
        """
        if self._fragment is not None:
            self._fragment.selected = False
            self._umlFrame.umlDiagram.RemoveShape(self._fragment)
            self._fragment.Show(False)
            self._umlFrame.refresh()
            self.logger.info(f'Undo created {self._fragment}')
        return True

    def _positionBehindLifelines(self, fragment: UmlSDCombinedFragment):
        """
        Place the combined fragment immediately after any existing combined
        fragments and before participant lifelines/messages in Z-order, matching
        SequenceDiagramLayout so lifelines enclosed by the fragment stay clickable.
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

    def _promptForFragmentConfiguration(self) -> bool:
        """
        Present DlgEditCombinedFragment so the user can configure the operator
        and operand guards upon placement.
        """
        if self._umlFrame.HasCapture():
            self._umlFrame.ReleaseMouse()

        try:
            with DlgEditCombinedFragment(
                parent=self._umlFrame,
                operator=self._operator,
                operands=self._operands
            ) as dlg:
                dialogResult: int = dlg.ShowModal()
                if dialogResult == ID_OK:
                    self._operator = dlg.operator
                    self._operands = dlg.operands
                    return True
                else:
                    return False
        finally:
            if self._umlFrame.HasCapture():
                self._umlFrame.ReleaseMouse()

    def _instantiateFragment(self) -> UmlSDCombinedFragment:
        """
        Construct the UmlSDCombinedFragment snapped vertically to the nearest time step.
        """
        layoutEngine:   SDLayoutEngine = SDLayoutEngine()
        headerBottomY:  int            = self._resolveHeaderBottomY(layoutEngine=layoutEngine)
        snappedTopY:    int            = layoutEngine.computeNearestTimeStepY(
            headerBottomY=headerBottomY,
            targetY=self._umlPosition.y
        )
        fragmentHeight: float          = self._computeInitialHeight()
        centerX:        float          = float(self._umlPosition.x)
        centerY:        float          = float(snappedTopY) + (fragmentHeight / 2.0)

        fragment: UmlSDCombinedFragment = UmlSDCombinedFragment(
            operator=self._operator,
            operands=self._operands,
            x=centerX,
            y=centerY,
            width=float(DEFAULT_FRAGMENT_WIDTH),
            height=fragmentHeight
        )
        return fragment

    def _resolveHeaderBottomY(self, layoutEngine: SDLayoutEngine) -> int:
        instances: List[UmlSDInstance] = self._umlFrame.getSDInstances()
        if len(instances) > 0:
            return round(instances[0].umlSDLifeLine.rectangle.top)
        else:
            return layoutEngine.parameters.startY

    def _computeInitialHeight(self) -> float:
        operandCount: int = len(self._operands)
        if operandCount >= 2:
            computedHeight: int = max(
                DEFAULT_MULTI_OPERAND_HEIGHT,
                operandCount * MIN_OPERAND_COMPARTMENT_HEIGHT
            )
            return float(computedHeight)
        else:
            return float(DEFAULT_SINGLE_OPERAND_HEIGHT)

    def _buildDefaultOperands(self, operator: SDFragmentOperator) -> SDInteractionOperands:
        operands: SDInteractionOperands = SDInteractionOperands([])
        if operator == SDFragmentOperator.ALT:
            operands.append(SDInteractionOperand(guard=DEFAULT_CONDITION_GUARD, startTimeStep=0, endTimeStep=1))
            operands.append(SDInteractionOperand(guard=DEFAULT_ELSE_GUARD, startTimeStep=1, endTimeStep=2))
        elif operator == SDFragmentOperator.PAR:
            operands.append(SDInteractionOperand(guard='', startTimeStep=0, endTimeStep=1))
            operands.append(SDInteractionOperand(guard='', startTimeStep=1, endTimeStep=2))
        elif operator == SDFragmentOperator.CRITICAL:
            operands.append(SDInteractionOperand(guard='', startTimeStep=0, endTimeStep=1))
        else:
            operands.append(SDInteractionOperand(guard=DEFAULT_CONDITION_GUARD, startTimeStep=0, endTimeStep=1))
        return operands
