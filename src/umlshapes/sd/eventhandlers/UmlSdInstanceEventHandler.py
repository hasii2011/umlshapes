from typing import Optional

from logging import Logger
from logging import getLogger

from wx import ClientDC
from wx import MOD_CMD

from wx.lib.ogl import ControlPoint
from wx.lib.ogl import ShapeEvtHandler

from umlshapes.preferences.UmlPreferences import UmlPreferences
from umlshapes.pubsubengine.UmlMessageType import UmlMessageType

from umlshapes.sd.UmlSDInstance import UmlSDInstance

from umlshapes.types.UmlDimensions import UmlDimensions
from umlshapes.types.UmlPosition import NO_POSITION

from umlshapes.UmlBaseEventHandler import UmlBaseEventHandler

MIN_BASE_LIFELINE_LENGTH: int = 80
MIN_LIFELINE_BOTTOM_PADDING: int = 30


class UmlSdInstanceEventHandler(UmlBaseEventHandler):

    def __init__(self, umlSdInstance: UmlSDInstance, previousEventHandler: ShapeEvtHandler):

        self.logger: Logger = getLogger(__name__)

        super().__init__(previousEventHandler=previousEventHandler, shape=umlSdInstance)
        self._umlSDInstance:         UmlSDInstance  = umlSdInstance
        self._preferences:           UmlPreferences = UmlPreferences()
        self._fixedY:                Optional[int]  = None
        self._fixedMouseY:           Optional[int]  = None
        self._initialWidth:          Optional[int]  = None
        self._initialLifeLineLength: Optional[int]  = None

    @property
    def umlSDInstance(self) -> UmlSDInstance:
        return self._umlSDInstance

    def OnBeginDragLeft(self, x: int, y: int, keys: int = 0, attachment: int = 0):
        """
        Overrides UmlBaseEventHandler.OnBeginDragLeft to record the baseline Y
        position so the instance is constrained strictly to horizontal dragging,
        and ensure the instance is selected so it is highlighted in red during drag.

        Args:
            x:
            y:
            keys:
            attachment:
        """
        umlShape: UmlSDInstance = self._umlSDInstance
        self._fixedY = round(umlShape.GetY())
        self._fixedMouseY = y

        if not umlShape.Selected():
            from umlshapes.frames.UmlFrame import UmlFrame

            umlFrame: UmlFrame = umlShape.umlFrame
            dc: ClientDC = ClientDC(umlFrame)
            umlFrame.PrepareDC(dc)
            if keys != MOD_CMD:
                self._unSelectAllShapesOnCanvas(umlShape, umlFrame, dc)
            umlShape.Select(True, dc)
            umlFrame.umlPubSubEngine.sendMessage(
                messageType=UmlMessageType.UML_SHAPE_SELECTED,
                frameId=umlFrame.id,
                umlShape=umlShape
            )
            umlFrame.refresh()

        super().OnBeginDragLeft(x, y, keys, attachment)

    def OnDragLeft(self, draw: bool, x: int, y: int, keys: int = 0, attachment: int = 0):
        """
        Overrides UmlBaseEventHandler.OnDragLeft to lock Y to the fixed baseline
        mouse Y so that movement and deltaXY are strictly horizontal.

        Args:
            draw:
            x:
            y:
            keys:
            attachment:
        """
        if self._fixedMouseY is None:
            self._fixedMouseY = y
            self._fixedY = round(self._umlSDInstance.GetY())

        super().OnDragLeft(draw, x, self._fixedMouseY, keys, attachment)

    def OnEndDragLeft(self, x: int, y: int, keys: int = 0, attachment: int = 0):
        """
        Overrides UmlBaseEventHandler.OnEndDragLeft to finalize the horizontal-only
        drag without applying a duplicate offset when live composite dragging is enabled.

        Args:
            x:
            y:
            keys:
            attachment:
        """
        from umlshapes.commands.shapemove.ShapesMovedCommand import ShapesMovedCommand
        from umlshapes.commands.shapemove.ShapeMoveInfo import MovedLinks
        from umlshapes.commands.shapemove.ShapeMoveInfo import MovedShapes
        from umlshapes.frames.UmlFrame import UmlFrame

        lockedY: int
        if self._fixedMouseY is not None:
            lockedY = self._fixedMouseY
        else:
            lockedY = y

        if self._preferences.enableCompositeShapeLiveDragging is True:
            self._previousPosition = NO_POSITION
            umlShape: UmlSDInstance = self._umlSDInstance
            umlShape.moveMaster = False

            umlFrame: UmlFrame = umlShape.umlFrame
            if umlFrame.HasCapture():
                umlFrame.ReleaseMouse()

            shapesMovedCommand: ShapesMovedCommand = ShapesMovedCommand(
                umlFrame=umlFrame,
                movedShapes=self._movedShapes,
                movedLinks=self._movedLinks
            )
            umlFrame.commandProcessor.Submit(command=shapesMovedCommand, storeIt=True)
            self._debugDumpMovedShapes()
            self._movedShapes = MovedShapes({})
            self._movedLinks = MovedLinks({})
            umlFrame.refresh()
        else:
            super().OnEndDragLeft(x, lockedY, keys, attachment)

        self._fixedY = None
        self._fixedMouseY = None

    def OnSizingBeginDragLeft(self, pt: ControlPoint, x: int, y: int, keys: int = 0, attachment: int = 0):
        """
        Begin interactive sizing of the lifeline.

        Args:
            pt:
            x:
            y:
            keys:
            attachment:
        """
        umlSDInstance: UmlSDInstance = self._umlSDInstance
        self._initialWidth = umlSDInstance.instanceWidth
        self._initialLifeLineLength = umlSDInstance.getLifeLineLength()
        self.logger.debug(f'OnSizingBeginDragLeft ({x}, {y})')

    def OnSizingDragLeft(self, pt: ControlPoint, draw: bool, x: int, y: int, keys: int = 0, attachment: int = 0):
        """
        Interactively adjust the lifeline length or instance width during drag.

        Args:
            pt:
            draw:
            x:
            y:
            keys:
            attachment:
        """
        from umlshapes.preferences.Defaults import MIN_INSTANCE_WIDTH
        from umlshapes.sd.UmlSDInstance import HANDLE_NAME_MIDDLE_LEFT
        from umlshapes.sd.UmlSDInstance import HANDLE_NAME_MIDDLE_RIGHT

        umlSDInstance: UmlSDInstance = self._umlSDInstance
        controlPoints: list[ControlPoint] = umlSDInstance.controlPoints

        if not self._preferences.autoFitInstanceWidth:
            if len(controlPoints) >= 3 and (pt is controlPoints[HANDLE_NAME_MIDDLE_LEFT] or pt is controlPoints[HANDLE_NAME_MIDDLE_RIGHT]):
                instanceCenterX: float = umlSDInstance.instanceName.GetX()
                halfWidth:       float = abs(x - instanceCenterX)
                newWidth:        int   = round(halfWidth * 2.0)
                if newWidth < MIN_INSTANCE_WIDTH:
                    newWidth = MIN_INSTANCE_WIDTH
                umlSDInstance.instanceWidth = newWidth
                umlSDInstance.umlFrame.refresh()
                return

        headerBottomY: int = round(umlSDInstance.umlSDLifeLine.rectangle.top)
        rawLength: int = round(y - headerBottomY)

        minAllowedLength: int = self._computeMinAllowedLifeLineLength(umlSDInstance=umlSDInstance)
        newLength: int
        if rawLength < minAllowedLength:
            newLength = minAllowedLength
        else:
            newLength = rawLength

        if self._preferences.uniformLifeLineLength:
            umlSDInstance.umlFrame.setAllLifeLinesLength(newLength)
        else:
            umlSDInstance.setLifeLineLength(newLength)
            umlSDInstance.umlFrame.refresh()

    def OnSizingEndDragLeft(self, pt: ControlPoint, x: int, y: int, keys: int = 0, attachment: int = 0):
        """
        Finalize interactive sizing of the lifeline or instance width.

        Args:
            pt:
            x:
            y:
            keys:
            attachment:
        """
        from umlshapes.preferences.Defaults import MIN_INSTANCE_WIDTH
        from umlshapes.sd.UmlSDInstance import HANDLE_NAME_MIDDLE_LEFT
        from umlshapes.sd.UmlSDInstance import HANDLE_NAME_MIDDLE_RIGHT

        umlSDInstance: UmlSDInstance = self._umlSDInstance
        controlPoints: list[ControlPoint] = umlSDInstance.controlPoints

        if not self._preferences.autoFitInstanceWidth:
            if len(controlPoints) >= 3 and (pt is controlPoints[HANDLE_NAME_MIDDLE_LEFT] or pt is controlPoints[HANDLE_NAME_MIDDLE_RIGHT]):

                oldWidth: int = umlSDInstance.instanceWidth
                if self._initialWidth is not None:
                    oldWidth = self._initialWidth
                instanceCenterX: float = umlSDInstance.instanceName.GetX()
                halfWidth:       float = abs(x - instanceCenterX)
                newWidth:        int   = round(halfWidth * 2.0)

                if newWidth < MIN_INSTANCE_WIDTH:
                    newWidth = MIN_INSTANCE_WIDTH
                umlSDInstance.instanceWidth = newWidth
                if umlSDInstance.instanceWidth != oldWidth:
                    umlSDInstance.umlFrame.frameModified = True
                umlSDInstance.umlFrame.refresh()

                self._initialWidth = None
                self._initialLifeLineLength = None
                return

        oldLength: int = umlSDInstance.getLifeLineLength()
        if self._initialLifeLineLength is not None:
            oldLength = self._initialLifeLineLength
        headerBottomY: int = round(umlSDInstance.umlSDLifeLine.rectangle.top)
        rawLength: int = round(y - headerBottomY)

        minAllowedLength: int = self._computeMinAllowedLifeLineLength(umlSDInstance=umlSDInstance)
        newLength: int
        if rawLength < minAllowedLength:
            newLength = minAllowedLength
        else:
            newLength = rawLength

        if self._preferences.uniformLifeLineLength:
            umlSDInstance.umlFrame.setAllLifeLinesLength(newLength)
        else:
            umlSDInstance.setLifeLineLength(newLength)
            umlSDInstance.umlFrame.refresh()

        if umlSDInstance.getLifeLineLength() != oldLength:
            umlSDInstance.umlFrame.frameModified = True

        self._initialWidth = None
        self._initialLifeLineLength = None

    def _computeMinAllowedLifeLineLength(self, umlSDInstance: UmlSDInstance) -> int:
        from umlshapes.sd.UmlSDMessage import UmlSDMessage

        maxMessageY: int = 0
        targetInstances: list[UmlSDInstance]
        if self._preferences.uniformLifeLineLength:
            targetInstances = umlSDInstance.umlFrame.getSDInstances()
        else:
            targetInstances = [umlSDInstance]

        for instance in targetInstances:
            for line in instance.umlSDLifeLine.GetLines():
                if isinstance(line, UmlSDMessage):
                    messageBottom: int = max(line.fromY, line.toY)
                    if messageBottom > maxMessageY:
                        maxMessageY = messageBottom

        headerBottomY: int = round(umlSDInstance.umlSDLifeLine.rectangle.top)
        requiredLength: int = (maxMessageY - headerBottomY) + MIN_LIFELINE_BOTTOM_PADDING
        if requiredLength < MIN_BASE_LIFELINE_LENGTH:
            return MIN_BASE_LIFELINE_LENGTH
        return requiredLength

    def OnEndSize(self, w: int, h: int):
        """
        We want to tell the lifeline to stretch or shrink to new size

        Args:
            w:
            h:
        """
        from umlshapes.sd.UmlSDLifeLine import UmlSDLifeLine

        umlSDInstance: UmlSDInstance = self._umlSDInstance
        umlSDLifeLine: UmlSDLifeLine = umlSDInstance.umlSDLifeLine

        umlSDLifeLine.adjustLifeLineTopPosition()

        super().OnEndSize(w, h)

    def OnDrawOutline(self, dc: ClientDC, x: int, y: int, w: int, h: int):
        """
        Overrides UmlBaseEventHandler.OnDrawOutline. Called when shape is moving
        or is resized. Enforces the fixed baseline Y position so the instance
        never drifts vertically.

        Args:
            dc:  This is a client DC; It won't draw on OS X
            x:  x position of center of shape
            y:  y position of center of shape
            w:  shape width
            h:  shape height
        """
        umlShape: UmlSDInstance = self._umlSDInstance
        targetY: int
        if self._fixedY is not None:
            targetY = self._fixedY
        else:
            targetY = round(umlShape.GetY())

        umlShape.Move(dc=dc, x=x, y=targetY, display=True)

        umlShape.size = UmlDimensions(width=round(w), height=round(h))
        umlShape.umlFrame.refresh()
