
from typing import Tuple
from typing import Optional
from typing import TYPE_CHECKING

from logging import Logger
from logging import getLogger

from wx import ID_OK
from wx import MOD_CMD
from wx import ClientDC

from umlshapes.UmlBaseEventHandler import UmlBaseEventHandler
from umlshapes.dialogs.DlgEditCombinedFragment import DlgEditCombinedFragment
from umlshapes.frames.UmlFrame import UmlFrame

from wx.lib.ogl import ControlPoint
from wx.lib.ogl import ShapeEvtHandler

from umlshapes.preferences.UmlPreferences import UmlPreferences
from umlshapes.pubsubengine.UmlMessageType import UmlMessageType

from umlshapes.sd.SDLayoutEngine import SDLayoutEngine
from umlshapes.sd.UmlSDCombinedFragment import UmlSDCombinedFragment
from umlshapes.types.UmlPosition import NO_POSITION

if TYPE_CHECKING:
    from umlshapes.sd.UmlSDInstance import UmlSDInstance

MIN_FRAGMENT_WIDTH: int = 100
MIN_FRAGMENT_HEIGHT: int = 40

HANDLE_TOP_LEFT: int = 0
HANDLE_TOP_MIDDLE: int = 1
HANDLE_TOP_RIGHT: int = 2
HANDLE_MIDDLE_RIGHT: int = 3
HANDLE_BOTTOM_RIGHT: int = 4
HANDLE_BOTTOM_MIDDLE: int = 5
HANDLE_BOTTOM_LEFT: int = 6
HANDLE_MIDDLE_LEFT: int = 7


class UmlSDCombinedFragmentEventHandler(UmlBaseEventHandler):
    """
    Event handler for sequence diagram combined fragments (alt, opt, loop, etc.).
    Manages interactive selection, dragging with vertical time step snapping,
    and 8-point boundary resizing snapped to participant time steps.
    """

    def __init__(
        self,
        umlSDCombinedFragment: UmlSDCombinedFragment,
        previousEventHandler: ShapeEvtHandler
    ):
        """
        Initialize the combined fragment event handler.

        Args:
            umlSDCombinedFragment: The combined fragment shape being managed.
            previousEventHandler:  The previous event handler in the chain.
        """
        super().__init__(previousEventHandler=previousEventHandler, shape=umlSDCombinedFragment)
        self.logger: Logger = getLogger(__name__)
        self._umlSDCombinedFragment: UmlSDCombinedFragment = umlSDCombinedFragment
        self._preferences:           UmlPreferences        = UmlPreferences()
        self._layoutEngine:          SDLayoutEngine        = SDLayoutEngine()

        self._dragStartX:        Optional[int]   = None
        self._dragStartY:        Optional[int]   = None
        self._initialFragmentX: Optional[float] = None
        self._initialFragmentY: Optional[float] = None

        self._activeHandleIndex: Optional[int]   = None
        self._initialLeft:       float           = 0.0
        self._initialRight:      float           = 0.0
        self._initialTop:        float           = 0.0
        self._initialBottom:     float           = 0.0

    def OnLeftClick(self, x: int, y: int, keys: int = 0, attachment: int = 0):
        """
        Handle left-click on the combined fragment to toggle selection state.

        Args:
            x: Click X position.
            y: Click Y position.
            keys: Modifier keys bitmask.
            attachment: Attachment point identifier.
        """
        fragment: UmlSDCombinedFragment = self._umlSDCombinedFragment
        umlFrame: UmlFrame              = fragment.umlFrame
        assert umlFrame is not None, 'Developer error: UmlSDCombinedFragment must have a umlFrame'

        dc: ClientDC = ClientDC(umlFrame)
        umlFrame.PrepareDC(dc)

        isCurrentlySelected: bool = fragment.Selected()
        newSelectionState: bool = not isCurrentlySelected

        if keys != MOD_CMD:
            self._unSelectAllShapesOnCanvas(fragment, umlFrame, dc)

        fragment.Select(newSelectionState, dc)

        if newSelectionState:
            umlFrame.umlPubSubEngine.sendMessage(
                messageType=UmlMessageType.UML_SHAPE_SELECTED,
                frameId=umlFrame.id,
                umlShape=fragment
            )

        umlFrame.refresh()

    def OnLeftDoubleClick(self, x: int, y: int, keys: int = 0, attachment: int = 0):
        """
        Overrides UmlBaseEventHandler.OnLeftDoubleClick to open the combined fragment edit dialog.

        Args:
            x: Click X position.
            y: Click Y position.
            keys: Modifier keys bitmask.
            attachment: Attachment point identifier.
        """
        super().OnLeftDoubleClick(x=x, y=y, keys=keys, attachment=attachment)

        fragment: UmlSDCombinedFragment = self._umlSDCombinedFragment
        umlFrame: UmlFrame             = fragment.umlFrame

        if umlFrame.HasCapture():
            umlFrame.ReleaseMouse()

        try:
            with DlgEditCombinedFragment(
                parent=umlFrame,
                operator=fragment.operator,
                operands=fragment.operands
            ) as dlg:
                if dlg.ShowModal() == ID_OK:
                    fragment.operator = dlg.operator
                    fragment.operands = dlg.operands
                    self._indicateFrameModified()
                    umlFrame.refresh()
        finally:
            if umlFrame.HasCapture():
                umlFrame.ReleaseMouse()

    def OnBeginDragLeft(self, x: int, y: int, keys: int = 0, attachment: int = 0):
        """
        Overrides UmlBaseEventHandler.OnBeginDragLeft to record initial
        coordinates when dragging begins, ensure selection, and initialize
        multi-shape drag tracking.

        Args:
            x: Initial drag X position.
            y: Initial drag Y position.
            keys: Modifier keys bitmask.
            attachment: Attachment point identifier.
        """
        fragment: UmlSDCombinedFragment = self._umlSDCombinedFragment
        self._dragStartX = x
        self._dragStartY = y
        initialFragmentX: float = fragment.x
        initialFragmentY: float = fragment.y
        self._initialFragmentX = initialFragmentX
        self._initialFragmentY = initialFragmentY

        umlFrame: UmlFrame = fragment.umlFrame
        if not fragment.Selected():
            dc: ClientDC = ClientDC(umlFrame)
            umlFrame.PrepareDC(dc)
            if keys != MOD_CMD:
                self._unSelectAllShapesOnCanvas(fragment, umlFrame, dc)
            fragment.Select(True, dc)
            umlFrame.umlPubSubEngine.sendMessage(
                messageType=UmlMessageType.UML_SHAPE_SELECTED,
                frameId=umlFrame.id,
                umlShape=fragment
            )
            umlFrame.refresh()

        self._handleTopLeftShapeDrag(
            umlShape=fragment,
            umlFrame=umlFrame,
            x=round(initialFragmentX),
            y=round(initialFragmentY)
        )

    def OnDragLeft(self, draw: bool, x: int, y: int, keys: int = 0, attachment: int = 0):
        """
        Handle interactive dragging with vertical time step snapping and propagate
        the snapped movement delta to other selected shapes.

        Args:
            draw: Whether to draw intermediate feedback.
            x: Current drag X coordinate.
            y: Current drag Y coordinate.
            keys: Modifier keys bitmask.
            attachment: Attachment point identifier.
        """
        if self._dragStartX is None:
            return
        if self._dragStartY is None:
            return
        if self._initialFragmentX is None:
            return
        if self._initialFragmentY is None:
            return

        fragment: UmlSDCombinedFragment = self._umlSDCombinedFragment
        deltaX: int = x - self._dragStartX
        deltaY: int = y - self._dragStartY

        newCenterX: float = self._initialFragmentX + deltaX

        halfHeight: float = fragment.GetHeight() / 2.0
        candidateTopY: int = round((self._initialFragmentY + deltaY) - halfHeight)
        headerBottomY: int = self._getHeaderBottomY()

        snappedTopY: int = self._layoutEngine.computeNearestTimeStepY(
            headerBottomY=headerBottomY,
            targetY=candidateTopY
        )
        newCenterY: float = snappedTopY + halfHeight

        fragment.setPosition(newCenterX, newCenterY)
        fragment.ResetControlPoints()

        umlFrame: UmlFrame = fragment.umlFrame
        self._handleTopLeftShapeDrag(
            umlShape=fragment,
            umlFrame=umlFrame,
            x=round(newCenterX),
            y=round(newCenterY)
        )
        umlFrame.refresh()

    def OnEndDragLeft(self, x: int, y: int, keys: int = 0, attachment: int = 0):
        """
        Overrides UmlBaseEventHandler.OnEndDragLeft to finalize dragging motion,
        submit the ShapesMovedCommand, and reset drag state variables.

        Args:
            x: Final drag X coordinate.
            y: Final drag Y coordinate.
            keys: Modifier keys bitmask.
            attachment: Attachment point identifier.
        """
        from umlshapes.commands.shapemove.ShapesMovedCommand import ShapesMovedCommand
        from umlshapes.commands.shapemove.ShapeMoveInfo import MovedLinks
        from umlshapes.commands.shapemove.ShapeMoveInfo import MovedShapes

        self.OnDragLeft(draw=False, x=x, y=y, keys=keys, attachment=attachment)
        self._dragStartX = None
        self._dragStartY = None
        self._initialFragmentX = None
        self._initialFragmentY = None

        self._previousPosition = NO_POSITION
        fragment: UmlSDCombinedFragment = self._umlSDCombinedFragment
        fragment.moveMaster = False

        umlFrame: UmlFrame = fragment.umlFrame
        if umlFrame.HasCapture():
            umlFrame.ReleaseMouse()

        shapesMovedCommand: ShapesMovedCommand = ShapesMovedCommand(
            umlFrame=umlFrame,
            movedShapes=self._movedShapes,
            movedLinks=self._movedLinks
        )
        umlFrame.commandProcessor.Submit(command=shapesMovedCommand, storeIt=True)
        self._movedShapes = MovedShapes({})
        self._movedLinks = MovedLinks({})

    def OnSizingBeginDragLeft(self, pt: ControlPoint, x: int, y: int, keys: int = 0, attachment: int = 0):
        """
        Record initial fragment bounds when a sizing handle drag begins.

        Args:
            pt: The control point handle being dragged.
            x: Initial drag X coordinate.
            y: Initial drag Y coordinate.
            keys: Modifier keys bitmask.
            attachment: Attachment point identifier.
        """
        controlPoints: list[ControlPoint] = self._umlSDCombinedFragment.getControlPoints()
        if pt in controlPoints:
            self._activeHandleIndex = controlPoints.index(pt)
        else:
            self._activeHandleIndex = None

        self._initialLeft, self._initialRight, self._initialTop, self._initialBottom = self._getFragmentBounds()

    def OnSizingDragLeft(self, pt: ControlPoint, draw: bool, x: int, y: int, keys: int = 0, attachment: int = 0):
        """
        Adjust fragment boundaries during handle drag, snapping top/bottom to time steps.

        Args:
            pt: The control point handle being dragged.
            draw: Whether to draw intermediate feedback.
            x: Current drag X coordinate.
            y: Current drag Y coordinate.
            keys: Modifier keys bitmask.
            attachment: Attachment point identifier.
        """
        # _activeHandleIndex is None when no sizing drag is active or the handle was not in controlPoints.
        if self._activeHandleIndex is None:
            return

        minWidth: float = float(MIN_FRAGMENT_WIDTH)
        minHeight: float = float(MIN_FRAGMENT_HEIGHT)

        newLeft:   float = self._initialLeft
        newRight:  float = self._initialRight
        newTop:    float = self._initialTop
        newBottom: float = self._initialBottom

        handleIndex:   int = self._activeHandleIndex
        headerBottomY: int = self._getHeaderBottomY()

        if handleIndex == HANDLE_TOP_LEFT or handleIndex == HANDLE_MIDDLE_LEFT or handleIndex == HANDLE_BOTTOM_LEFT:
            maxLeft: float = newRight - minWidth
            if float(x) > maxLeft:
                newLeft = maxLeft
            else:
                newLeft = float(x)

        if handleIndex == HANDLE_TOP_RIGHT or handleIndex == HANDLE_MIDDLE_RIGHT or handleIndex == HANDLE_BOTTOM_RIGHT:
            minRight: float = newLeft + minWidth
            if float(x) < minRight:
                newRight = minRight
            else:
                newRight = float(x)

        if handleIndex == HANDLE_TOP_LEFT or handleIndex == HANDLE_TOP_MIDDLE or handleIndex == HANDLE_TOP_RIGHT:
            snappedTop: int = self._layoutEngine.computeNearestTimeStepY(
                headerBottomY=headerBottomY,
                targetY=y
            )
            maxTop: int = round(newBottom - minHeight)
            if snappedTop > maxTop:
                newTop = float(maxTop)
            else:
                newTop = float(snappedTop)
        elif handleIndex == HANDLE_BOTTOM_LEFT or handleIndex == HANDLE_BOTTOM_MIDDLE or handleIndex == HANDLE_BOTTOM_RIGHT:
            snappedBottom: int = self._layoutEngine.computeNearestTimeStepY(
                headerBottomY=headerBottomY,
                targetY=y
            )
            minBottom: int = round(newTop + minHeight)
            if snappedBottom < minBottom:
                newBottom = float(minBottom)
            else:
                newBottom = float(snappedBottom)

        newWidth:   float = newRight - newLeft
        newHeight:  float = newBottom - newTop
        newCenterX: float = (newLeft + newRight) / 2.0
        newCenterY: float = (newTop + newBottom) / 2.0

        fragment: UmlSDCombinedFragment = self._umlSDCombinedFragment
        fragment.SetSize(newWidth, newHeight)
        fragment.setPosition(newCenterX, newCenterY)
        fragment.ResetControlPoints()

        umlFrame: UmlFrame = fragment.umlFrame
        assert umlFrame is not None, 'Developer error: UmlSDCombinedFragment must have a umlFrame'
        umlFrame.refresh()

    def OnSizingEndDragLeft(self, pt: ControlPoint, x: int, y: int, keys: int = 0, attachment: int = 0):
        """
        Finalize interactive boundary sizing drag.

        Args:
            pt: The control point handle released.
            x: Final drag X coordinate.
            y: Final drag Y coordinate.
            keys: Modifier keys bitmask.
            attachment: Attachment point identifier.
        """

        leftBefore:   float
        rightBefore:  float
        topBefore:    float
        bottomBefore: float
        if self._activeHandleIndex is not None:
            leftBefore   = self._initialLeft
            rightBefore  = self._initialRight
            topBefore    = self._initialTop
            bottomBefore = self._initialBottom
        else:
            leftBefore, rightBefore, topBefore, bottomBefore = self._getFragmentBounds()

        self.OnSizingDragLeft(pt=pt, draw=False, x=x, y=y, keys=keys, attachment=attachment)

        leftAfter:   float
        rightAfter:  float
        topAfter:    float
        bottomAfter: float
        leftAfter, rightAfter, topAfter, bottomAfter = self._getFragmentBounds()

        boundsChanged: bool = (
            leftAfter != leftBefore
            or rightAfter != rightBefore
            or topAfter != topBefore
            or bottomAfter != bottomBefore
        )

        self._activeHandleIndex = None
        self._initialLeft       = 0.0
        self._initialRight      = 0.0
        self._initialTop        = 0.0
        self._initialBottom     = 0.0

        fragment: UmlSDCombinedFragment = self._umlSDCombinedFragment
        umlFrame: UmlFrame              = fragment.umlFrame
        assert umlFrame is not None, 'Developer error: UmlSDCombinedFragment must have a umlFrame'
        if umlFrame.HasCapture():
            umlFrame.ReleaseMouse()
        if boundsChanged:
            umlFrame.frameModified = True

    def _getFragmentBounds(self) -> Tuple[float, float, float, float]:
        """
        Compute the current (left, right, top, bottom) bounds of the combined fragment.
        """
        fragment: UmlSDCombinedFragment = self._umlSDCombinedFragment
        halfWidth:  float = fragment.GetWidth() / 2.0
        halfHeight: float = fragment.GetHeight() / 2.0
        return (
            fragment.GetX() - halfWidth,
            fragment.GetX() + halfWidth,
            fragment.GetY() - halfHeight,
            fragment.GetY() + halfHeight
        )

    def _getHeaderBottomY(self) -> int:
        """
        Determine the baseline header bottom Y from participant lifelines on the canvas.
        Falls back to default startY if no lifelines exist.
        """
        umlFrame: Optional[UmlFrame] = self._umlSDCombinedFragment.umlFrame
        if umlFrame is not None:
            if hasattr(umlFrame, 'getSDInstances'):
                instances: list['UmlSDInstance'] = getattr(umlFrame, 'getSDInstances')()
                if len(instances) > 0:
                    return round(instances[0].umlSDLifeLine.rectangle.top)
        return self._layoutEngine.parameters.startY
