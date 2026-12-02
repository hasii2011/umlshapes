
from typing import List

from unittest import TestSuite
from unittest import defaultTestLoader
from unittest import main as unitTestMain

from codeallyadvanced.ui.UnitTestBaseW import UnitTestBaseW

from wx.lib.ogl import OGLInitialize

from umlshapes.commands.CommandCreateSDInstance import CommandCreateSDInstance
from umlshapes.frames.SequenceDiagramFrame import SequenceDiagramFrame
from umlshapes.preferences.UmlPreferences import UmlPreferences
from umlshapes.pubsubengine.IUmlPubSubEngine import IUmlPubSubEngine
from umlshapes.pubsubengine.UmlPubSubEngine import UmlPubSubEngine
from umlshapes.sd.SDMessageCreationHandler import SDMessageCreationHandler
from umlshapes.sd.SDMessageType import SDMessageType
from umlshapes.sd.UmlSDExecution import UmlSDExecution
from umlshapes.sd.UmlSDInstance import UmlSDInstance
from umlshapes.sd.UmlSDLifeLine import UmlSDLifeLine
from umlshapes.sd.UmlSDMessage import UmlSDMessage
from umlshapes.sd.eventhandlers.UmlSDLifeLineEventHandler import LifeLineClickDetails
from umlshapes.sd.eventhandlers.UmlSDMessageEventHandler import UmlSDMessageEventHandler
from umlshapes.types.UmlPosition import UmlPosition

CLIENT_X:       int = 120
SERVER_X:       int = 320
INSTANCE_Y:     int = 50
CLICK_Y:        int = 160
REFLEXIVE_TO_Y: int = 200
LOST_DEST_X:    int = 240
FOUND_SRC_X:    int = 40


class TestCreateSDMessageCommand(UnitTestBaseW):
    """
    Unit tests for CreateSDMessageCommand and SDMessageCreationHandler Undo/Redo
    across synchronous, asynchronous, return, reflexive, lost, and found messages.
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
        self._preferences: UmlPreferences = UmlPreferences()
        self._client: UmlSDInstance = self._createInstance(name='Client', x=CLIENT_X)
        self._server: UmlSDInstance = self._createInstance(name='Server', x=SERVER_X)
        self._sdFrame.commandProcessor.ClearCommands()
        self._handler: SDMessageCreationHandler = SDMessageCreationHandler(
            sequenceDiagramFrame=self._sdFrame,
            umlPubSubEngine=self._umlPubSubEngine
        )

    def tearDown(self):
        super().tearDown()

    def _createInstance(self, name: str, x: int) -> UmlSDInstance:
        command: CommandCreateSDInstance = CommandCreateSDInstance(
            umlFrame=self._sdFrame,
            umlPosition=UmlPosition(x=x, y=INSTANCE_Y),
            umlPubSubEngine=self._umlPubSubEngine,
            instanceName=name
        )
        command.Do()
        umlSDInstance: UmlSDInstance | None = command.umlSDInstance
        assert umlSDInstance is not None
        return umlSDInstance

    def _findCreatedMessage(self) -> UmlSDMessage:
        messages: List[UmlSDMessage] = [
            shape for shape in self._sdFrame.umlDiagram.shapes
            if isinstance(shape, UmlSDMessage)
        ]
        self.assertEqual(1, len(messages))
        return messages[0]

    def _verifyUndoRedoForMessage(
        self,
        message:           UmlSDMessage,
        fromLifeLine:      UmlSDLifeLine | None,
        toLifeLine:        UmlSDLifeLine | None,
        expectExecution:   bool
    ):
        self.assertIn(message, self._sdFrame.umlDiagram.shapes)
        self.assertIn(message.messageLabel, self._sdFrame.umlDiagram.shapes)
        self.assertTrue(message.IsShown())
        self.assertIsInstance(message.GetEventHandler(), UmlSDMessageEventHandler)

        execution: UmlSDExecution | None = None
        if expectExecution:
            assert toLifeLine is not None
            self.assertEqual(1, len(toLifeLine.executions))
            execution = toLifeLine.executions[0]
            self.assertIn(execution, self._sdFrame.umlDiagram.shapes)

        self.assertTrue(self._sdFrame.commandProcessor.CanUndo())
        self._sdFrame.commandProcessor.Undo()

        self.assertNotIn(message, self._sdFrame.umlDiagram.shapes)
        self.assertNotIn(message.messageLabel, self._sdFrame.umlDiagram.shapes)
        self.assertFalse(message.IsShown())
        if fromLifeLine is not None:
            self.assertNotIn(message, fromLifeLine.GetLines())
        if toLifeLine is not None:
            self.assertNotIn(message, toLifeLine.GetLines())
        if execution is not None and toLifeLine is not None:
            self.assertNotIn(execution, toLifeLine.executions)
            self.assertNotIn(execution, self._sdFrame.umlDiagram.shapes)

        self.assertTrue(self._sdFrame.commandProcessor.CanRedo())
        self._sdFrame.commandProcessor.Redo()

        self.assertIn(message, self._sdFrame.umlDiagram.shapes)
        self.assertIn(message.messageLabel, self._sdFrame.umlDiagram.shapes)
        self.assertTrue(message.IsShown())
        if fromLifeLine is not None:
            self.assertIn(message, fromLifeLine.GetLines())
        if toLifeLine is not None:
            self.assertIn(message, toLifeLine.GetLines())
        if execution is not None and toLifeLine is not None:
            self.assertIn(execution, toLifeLine.executions)
            self.assertIn(execution, self._sdFrame.umlDiagram.shapes)

    def testCreateSynchronousAsynchronousAndReturnMessagesUndoRedo(self):
        """
        Verify Undo/Redo for synchronous, asynchronous, and return messages.
        """
        clientLifeLine: UmlSDLifeLine = self._client.umlSDLifeLine
        serverLifeLine: UmlSDLifeLine = self._server.umlSDLifeLine

        for msgType in (SDMessageType.SYNCHRONOUS, SDMessageType.ASYNCHRONOUS, SDMessageType.RETURN):
            self._sdFrame.commandProcessor.ClearCommands()
            self._handler.messageType = msgType
            self._handler._startDetails = LifeLineClickDetails(
                lifeLine=clientLifeLine,
                clickPosition=UmlPosition(x=CLIENT_X, y=CLICK_Y)
            )
            self._handler._hookThemUp(
                endDetails=LifeLineClickDetails(
                    lifeLine=serverLifeLine,
                    clickPosition=UmlPosition(x=SERVER_X, y=CLICK_Y)
                )
            )

            createdMessage: UmlSDMessage = self._findCreatedMessage()
            expectExec: bool = self._preferences.autoGenerateExecutions and msgType != SDMessageType.RETURN
            self._verifyUndoRedoForMessage(
                message=createdMessage,
                fromLifeLine=clientLifeLine,
                toLifeLine=serverLifeLine,
                expectExecution=expectExec
            )

            self._sdFrame.commandProcessor.Undo()

    def testCreateReflexiveMessageUndoRedo(self):
        """
        Verify Undo/Redo for a reflexive self-call message.
        """
        clientLifeLine: UmlSDLifeLine = self._client.umlSDLifeLine

        self._handler.messageType = SDMessageType.SYNCHRONOUS
        self._handler._startDetails = LifeLineClickDetails(
            lifeLine=clientLifeLine,
            clickPosition=UmlPosition(x=CLIENT_X, y=CLICK_Y)
        )
        self._handler._hookThemUp(
            endDetails=LifeLineClickDetails(
                lifeLine=clientLifeLine,
                clickPosition=UmlPosition(x=CLIENT_X, y=REFLEXIVE_TO_Y)
            )
        )

        createdMessage: UmlSDMessage = self._findCreatedMessage()
        self._verifyUndoRedoForMessage(
            message=createdMessage,
            fromLifeLine=clientLifeLine,
            toLifeLine=clientLifeLine,
            expectExecution=self._preferences.autoGenerateExecutions
        )

    def testCreateLostMessageUndoRedo(self):
        """
        Verify Undo/Redo for a lost message.
        """
        clientLifeLine: UmlSDLifeLine = self._client.umlSDLifeLine
        createdMessage: UmlSDMessage  = self._handler.createLostMessage(
            startLifeLine=clientLifeLine,
            fromY=CLICK_Y,
            destX=LOST_DEST_X,
            messageName='lostCall()'
        )

        self._verifyUndoRedoForMessage(
            message=createdMessage,
            fromLifeLine=clientLifeLine,
            toLifeLine=None,
            expectExecution=False
        )

    def testCreateFoundMessageUndoRedo(self):
        """
        Verify Undo/Redo for a found message.
        """
        serverLifeLine: UmlSDLifeLine = self._server.umlSDLifeLine
        createdMessage: UmlSDMessage  = self._handler.createFoundMessage(
            destLifeLine=serverLifeLine,
            toY=CLICK_Y,
            sourceX=FOUND_SRC_X,
            messageName='foundCall()'
        )

        self._verifyUndoRedoForMessage(
            message=createdMessage,
            fromLifeLine=None,
            toLifeLine=serverLifeLine,
            expectExecution=self._preferences.autoGenerateExecutions
        )


def suite() -> TestSuite:
    testSuite: TestSuite = TestSuite()
    testSuite.addTest(defaultTestLoader.loadTestsFromTestCase(testCaseClass=TestCreateSDMessageCommand))
    return testSuite


if __name__ == '__main__':
    unitTestMain()
