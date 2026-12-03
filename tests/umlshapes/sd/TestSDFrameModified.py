
from typing import List

from unittest import TestSuite
from unittest import defaultTestLoader
from unittest import main as unitTestMain

from unittest.mock import patch

from codeallyadvanced.ui.UnitTestBaseW import UnitTestBaseW

from wx.lib.ogl import ControlPoint
from wx.lib.ogl import OGLInitialize

from umlshapes.commands.CommandCreateSDCombinedFragment import CommandCreateSDCombinedFragment
from umlshapes.commands.CommandCreateSDInstance import CommandCreateSDInstance
from umlshapes.frames.SequenceDiagramFrame import SequenceDiagramFrame

from umlshapes.pubsubengine.IUmlPubSubEngine import IUmlPubSubEngine
from umlshapes.pubsubengine.UmlMessageType import UmlMessageType
from umlshapes.pubsubengine.UmlPubSubEngine import UmlPubSubEngine

from umlshapes.sd.SDFragmentOperator import SDFragmentOperator
from umlshapes.sd.SDInteractionOperand import SDInteractionOperand
from umlshapes.sd.SDInteractionOperand import SDInteractionOperands
from umlshapes.sd.SDMessageCreationHandler import SDMessageCreationHandler
from umlshapes.sd.SDMessageType import SDMessageType
from umlshapes.sd.UmlSDCombinedFragment import UmlSDCombinedFragment
from umlshapes.sd.UmlSDExecution import UmlSDExecution
from umlshapes.sd.UmlSDInstance import HANDLE_LIFELINE_BOTTOM
from umlshapes.sd.UmlSDInstance import UmlSDInstance
from umlshapes.sd.UmlSDLifeLine import UmlSDLifeLine

from umlshapes.sd.eventhandlers.UmlSDCombinedFragmentEventHandler import HANDLE_BOTTOM_MIDDLE
from umlshapes.sd.eventhandlers.UmlSDCombinedFragmentEventHandler import UmlSDCombinedFragmentEventHandler
from umlshapes.sd.eventhandlers.UmlSDExecutionEventHandler import UmlSDExecutionEventHandler
from umlshapes.sd.eventhandlers.UmlSDLifeLineEventHandler import LifeLineClickDetails
from umlshapes.sd.eventhandlers.UmlSdInstanceEventHandler import UmlSdInstanceEventHandler

from umlshapes.types.UmlPosition import UmlPosition

CLIENT_X:         int   = 120
SERVER_X:         int   = 320
INSTANCE_Y:       int   = 50
MESSAGE_Y:        int   = 160
LOST_DEST_X:      int   = 240
FOUND_SRC_X:      int   = 40
EXEC_START_Y:     int   = 120
EXEC_END_Y:       int   = 160
EXEC_DRAG_END_Y:  int   = 200
FRAGMENT_X:       float = 220.0
FRAGMENT_Y:       float = 170.0
FRAGMENT_W:       float = 220.0
FRAGMENT_H:       float = 120.0
FRAGMENT_DRAG_Y:  int   = 300
LIFELINE_DRAG_Y:  int   = 400


class TestSDFrameModified(UnitTestBaseW):
    """
    Unit tests verifying frameModified and FRAME_MODIFIED pub/sub notifications
    for Sequence Diagram creation commands and sizing event handlers.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()

    def setUp(self):
        super().setUp()
        OGLInitialize()
        self._umlPubSubEngine: IUmlPubSubEngine     = UmlPubSubEngine()
        self._sdFrame:         SequenceDiagramFrame = SequenceDiagramFrame(
            parent=self._listeningWindow,
            umlPubSubEngine=self._umlPubSubEngine
        )
        self._modifiedEvents: List[str] = []
        self._umlPubSubEngine.subscribe(
            messageType=UmlMessageType.FRAME_MODIFIED,
            frameId=self._sdFrame.id,
            listener=self._onFrameModified
        )

    def tearDown(self):
        super().tearDown()

    def _onFrameModified(self, modifiedFrameId: str):
        self._modifiedEvents.append(modifiedFrameId)

    def _resetModifiedTracking(self):
        self._sdFrame.frameModified = False
        self._modifiedEvents.clear()

    def _createInstance(self, name: str, x: int) -> UmlSDInstance:
        command: CommandCreateSDInstance = CommandCreateSDInstance(
            umlFrame=self._sdFrame,
            umlPosition=UmlPosition(x=x, y=INSTANCE_Y),
            umlPubSubEngine=self._umlPubSubEngine,
            instanceName=name
        )
        self._sdFrame.commandProcessor.Submit(command)
        umlSDInstance: UmlSDInstance | None = command.umlSDInstance
        assert umlSDInstance is not None
        return umlSDInstance

    def testCreateSDInstanceSetsFrameModifiedOnDoAndUndo(self):
        """
        Verify CommandCreateSDInstance marks frameModified on Do and Undo.
        """
        self._resetModifiedTracking()
        self._createInstance(name='Client', x=CLIENT_X)
        self.assertTrue(self._sdFrame.frameModified)
        self.assertGreaterEqual(len(self._modifiedEvents), 1)

        self._resetModifiedTracking()
        self._sdFrame.commandProcessor.Undo()
        self.assertTrue(self._sdFrame.frameModified)
        self.assertGreaterEqual(len(self._modifiedEvents), 1)

    def testCreateSDCombinedFragmentSetsFrameModifiedOnDoAndUndo(self):
        """
        Verify CommandCreateSDCombinedFragment marks frameModified on Do and Undo.
        """
        self._resetModifiedTracking()
        command: CommandCreateSDCombinedFragment = CommandCreateSDCombinedFragment(
            umlFrame=self._sdFrame,
            umlPosition=UmlPosition(x=round(FRAGMENT_X), y=round(FRAGMENT_Y)),
            operator=SDFragmentOperator.LOOP
        )
        with patch.object(CommandCreateSDCombinedFragment, '_promptForFragmentConfiguration', return_value=True):
            self.assertTrue(self._sdFrame.commandProcessor.Submit(command))

        self.assertTrue(self._sdFrame.frameModified)
        self.assertGreaterEqual(len(self._modifiedEvents), 1)

        self._resetModifiedTracking()
        self._sdFrame.commandProcessor.Undo()
        self.assertTrue(self._sdFrame.frameModified)
        self.assertGreaterEqual(len(self._modifiedEvents), 1)

    def testSDMessageCreationSetsFrameModifiedOnCreateAndUndo(self):
        """
        Verify SDMessageCreationHandler (_hookThemUp, createLostMessage, createFoundMessage)
        and CreateSDMessageCommand.Undo mark frameModified.
        """
        client: UmlSDInstance = self._createInstance(name='Client', x=CLIENT_X)
        server: UmlSDInstance = self._createInstance(name='Server', x=SERVER_X)
        handler: SDMessageCreationHandler = SDMessageCreationHandler(
            sequenceDiagramFrame=self._sdFrame,
            umlPubSubEngine=self._umlPubSubEngine
        )

        self._resetModifiedTracking()
        handler.messageType = SDMessageType.SYNCHRONOUS
        handler._startDetails = LifeLineClickDetails(
            lifeLine=client.umlSDLifeLine,
            clickPosition=UmlPosition(x=CLIENT_X, y=MESSAGE_Y)
        )
        handler._hookThemUp(
            endDetails=LifeLineClickDetails(
                lifeLine=server.umlSDLifeLine,
                clickPosition=UmlPosition(x=SERVER_X, y=MESSAGE_Y)
            )
        )
        self.assertTrue(self._sdFrame.frameModified)
        self.assertGreaterEqual(len(self._modifiedEvents), 1)

        self._resetModifiedTracking()
        self._sdFrame.commandProcessor.Undo()
        self.assertTrue(self._sdFrame.frameModified)

        self._resetModifiedTracking()
        handler.createLostMessage(startLifeLine=client.umlSDLifeLine, fromY=MESSAGE_Y, destX=LOST_DEST_X)
        self.assertTrue(self._sdFrame.frameModified)

        self._resetModifiedTracking()
        handler.createFoundMessage(destLifeLine=server.umlSDLifeLine, toY=MESSAGE_Y, sourceX=FOUND_SRC_X)
        self.assertTrue(self._sdFrame.frameModified)

    def testSDInstanceSizingSetsFrameModifiedOnlyWhenChanged(self):
        """
        Verify UmlSdInstanceEventHandler.OnSizingEndDragLeft marks frameModified when length changes.
        """
        client:  UmlSDInstance             = self._createInstance(name='Client', x=CLIENT_X)
        client.MakeControlPoints()
        handler: UmlSdInstanceEventHandler = client.GetEventHandler()
        bottomHandle: ControlPoint         = client.controlPoints[HANDLE_LIFELINE_BOTTOM]

        self._resetModifiedTracking()
        currentBottomY: int = round(client.umlSDLifeLine.rectangle.bottom)
        handler.OnSizingBeginDragLeft(pt=bottomHandle, x=CLIENT_X, y=currentBottomY)
        handler.OnSizingEndDragLeft(pt=bottomHandle, x=CLIENT_X, y=currentBottomY)
        self.assertFalse(self._sdFrame.frameModified)
        self.assertEqual(0, len(self._modifiedEvents))

        self._resetModifiedTracking()
        handler.OnSizingBeginDragLeft(pt=bottomHandle, x=CLIENT_X, y=currentBottomY)
        handler.OnSizingDragLeft(pt=bottomHandle, draw=False, x=CLIENT_X, y=LIFELINE_DRAG_Y)
        handler.OnSizingEndDragLeft(pt=bottomHandle, x=CLIENT_X, y=LIFELINE_DRAG_Y)
        self.assertTrue(self._sdFrame.frameModified)
        self.assertGreaterEqual(len(self._modifiedEvents), 1)

    def testSDExecutionSizingSetsFrameModifiedOnlyWhenChanged(self):
        """
        Verify UmlSDExecutionEventHandler.OnSizingEndDragLeft marks frameModified when span changes.
        """
        server:         UmlSDInstance              = self._createInstance(name='Server', x=SERVER_X)
        serverLifeLine: UmlSDLifeLine              = server.umlSDLifeLine
        execution:      UmlSDExecution             = UmlSDExecution(
            lifeLine=serverLifeLine,
            startY=EXEC_START_Y,
            endY=EXEC_END_Y
        )
        serverLifeLine.addExecution(execution=execution)
        execution.MakeControlPoints()
        handler:      UmlSDExecutionEventHandler = execution.GetEventHandler()
        bottomHandle: ControlPoint               = execution.GetControlPoints()[1]

        self._resetModifiedTracking()
        handler.OnSizingBeginDragLeft(pt=bottomHandle, x=SERVER_X, y=EXEC_END_Y)
        handler.OnSizingEndDragLeft(pt=bottomHandle, x=SERVER_X, y=EXEC_END_Y)
        self.assertFalse(self._sdFrame.frameModified)
        self.assertEqual(0, len(self._modifiedEvents))

        self._resetModifiedTracking()
        handler.OnSizingBeginDragLeft(pt=bottomHandle, x=SERVER_X, y=EXEC_END_Y)
        handler.OnSizingDragLeft(pt=bottomHandle, draw=False, x=SERVER_X, y=EXEC_DRAG_END_Y)
        handler.OnSizingEndDragLeft(pt=bottomHandle, x=SERVER_X, y=EXEC_DRAG_END_Y)
        self.assertTrue(self._sdFrame.frameModified)
        self.assertGreaterEqual(len(self._modifiedEvents), 1)

    def testSDCombinedFragmentSizingSetsFrameModifiedOnlyWhenChanged(self):
        """
        Verify UmlSDCombinedFragmentEventHandler.OnSizingEndDragLeft marks frameModified when bounds change.
        """
        operands: SDInteractionOperands = SDInteractionOperands([
            SDInteractionOperand(guard='cond', startTimeStep=0, endTimeStep=1)
        ])
        fragment: UmlSDCombinedFragment = UmlSDCombinedFragment(
            operator=SDFragmentOperator.OPT,
            operands=operands,
            x=FRAGMENT_X,
            y=FRAGMENT_Y,
            width=FRAGMENT_W,
            height=FRAGMENT_H
        )
        fragment.umlFrame = self._sdFrame
        self._sdFrame.umlDiagram.AddShape(fragment)
        fragment.Show(True)
        fragment.MakeControlPoints()

        handler:      UmlSDCombinedFragmentEventHandler = fragment.GetEventHandler()
        bottomHandle: ControlPoint                      = fragment.getControlPoints()[HANDLE_BOTTOM_MIDDLE]
        initialBottomY: int                             = round(FRAGMENT_Y + (FRAGMENT_H / 2.0))

        self._resetModifiedTracking()
        handler.OnSizingBeginDragLeft(pt=bottomHandle, x=round(FRAGMENT_X), y=initialBottomY)
        handler.OnSizingEndDragLeft(pt=bottomHandle, x=round(FRAGMENT_X), y=initialBottomY)
        self.assertFalse(self._sdFrame.frameModified)
        self.assertEqual(0, len(self._modifiedEvents))

        self._resetModifiedTracking()
        handler.OnSizingBeginDragLeft(pt=bottomHandle, x=round(FRAGMENT_X), y=initialBottomY)
        handler.OnSizingDragLeft(pt=bottomHandle, draw=False, x=round(FRAGMENT_X), y=FRAGMENT_DRAG_Y)
        handler.OnSizingEndDragLeft(pt=bottomHandle, x=round(FRAGMENT_X), y=FRAGMENT_DRAG_Y)
        self.assertTrue(self._sdFrame.frameModified)
        self.assertGreaterEqual(len(self._modifiedEvents), 1)


def suite() -> TestSuite:
    testSuite: TestSuite = TestSuite()
    testSuite.addTest(defaultTestLoader.loadTestsFromTestCase(testCaseClass=TestSDFrameModified))
    return testSuite


if __name__ == '__main__':
    unitTestMain()
