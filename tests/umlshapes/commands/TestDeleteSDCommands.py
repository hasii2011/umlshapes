
from typing import List

from unittest import TestSuite
from unittest import defaultTestLoader
from unittest import main as unitTestMain

from codeallyadvanced.ui.UnitTestBaseW import UnitTestBaseW

from wx.lib.ogl import OGLInitialize

from umlmodel.SDMessage import SDMessage

from umlshapes.commands.CommandCreateSDInstance import CommandCreateSDInstance
from umlshapes.commands.DeleteSDInstanceCommand import DeleteSDInstanceCommand
from umlshapes.commands.DeleteSDExecutionCommand import DeleteSDExecutionCommand
from umlshapes.commands.DeleteSDCombinedFragmentCommand import DeleteSDCombinedFragmentCommand

from umlshapes.frames.SequenceDiagramFrame import SequenceDiagramFrame

from umlshapes.pubsubengine.UmlMessageType import UmlMessageType
from umlshapes.pubsubengine.UmlPubSubEngine import UmlPubSubEngine
from umlshapes.pubsubengine.IUmlPubSubEngine import IUmlPubSubEngine

from umlshapes.sd.SDFragmentOperator import SDFragmentOperator

from umlshapes.sd.SDInteractionOperand import SDInteractionOperand
from umlshapes.sd.SDInteractionOperand import SDInteractionOperands

from umlshapes.sd.SDMessageType import SDMessageType

from umlshapes.sd.UmlSDCombinedFragment import UmlSDCombinedFragment

from umlshapes.sd.UmlSDMessage import UmlSDMessage
from umlshapes.sd.UmlSDLifeLine import UmlSDLifeLine
from umlshapes.sd.UmlSDInstance import UmlSDInstance
from umlshapes.sd.UmlSDExecution import UmlSDExecution

from umlshapes.types.UmlPosition import UmlPosition

CLIENT_X:       int = 120
SERVER_X:       int = 320
INSTANCE_Y:     int = 50
EXEC_START_Y:   int = 120
EXEC_END_Y:     int = 160
MESSAGE_Y:      int = 120
FRAGMENT_X:     float = 220.0
FRAGMENT_Y:     float = 180.0
FRAGMENT_W:     float = 220.0
FRAGMENT_H:     float = 120.0


class TestDeleteSDCommands(UnitTestBaseW):
    """
    Unit tests for DeleteSDInstanceCommand, DeleteSDCombinedFragmentCommand,
    DeleteSDExecutionCommand, and UmlFrameOperationsListener._cutShapes integration.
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

    def _attachMessage(
        self,
        fromLifeLine: UmlSDLifeLine,
        toLifeLine:   UmlSDLifeLine,
        execution:    UmlSDExecution | None = None
    ) -> UmlSDMessage:
        sdMessage: SDMessage = SDMessage(
            message='process()',
            src=fromLifeLine.sdInstance,
            sourceY=MESSAGE_Y,
            dst=toLifeLine.sdInstance,
            destinationY=MESSAGE_Y
        )
        umlMessage: UmlSDMessage = UmlSDMessage(
            sdMessage=sdMessage,
            messageType=SDMessageType.SYNCHRONOUS
        )
        umlMessage.umlFrame = self._sdFrame
        fromLifeLine.addMessage(umlSDMessage=umlMessage, destinationLifeLine=toLifeLine)
        umlMessage.fromY = MESSAGE_Y
        umlMessage.toY   = MESSAGE_Y
        if execution is not None:
            umlMessage.execution = execution
        self._sdFrame.umlDiagram.AddShape(umlMessage)
        umlMessage.Show(True)
        self._sdFrame.umlDiagram.AddShape(umlMessage.messageLabel)
        umlMessage.messageLabel.Show(True)
        return umlMessage

    def testDeleteSDInstanceWithExecutionsAndMessagesUndoRedo(self):
        """
        Verify DeleteSDInstanceCommand detaches connected messages and executions and restores all on Undo.
        """
        client: UmlSDInstance = self._createInstance(name='Client', x=CLIENT_X)
        server: UmlSDInstance = self._createInstance(name='Server', x=SERVER_X)

        serverLifeLine: UmlSDLifeLine = server.umlSDLifeLine
        clientLifeLine: UmlSDLifeLine = client.umlSDLifeLine

        execution: UmlSDExecution = UmlSDExecution(
            lifeLine=serverLifeLine,
            startY=EXEC_START_Y,
            endY=EXEC_END_Y
        )
        serverLifeLine.addExecution(execution=execution)

        umlMessage: UmlSDMessage = self._attachMessage(
            fromLifeLine=clientLifeLine,
            toLifeLine=serverLifeLine,
            execution=execution
        )

        command: DeleteSDInstanceCommand = DeleteSDInstanceCommand(
            partialName='Delete-',
            umlSDInstance=server,
            umlPubSubEngine=self._umlPubSubEngine
        )
        self.assertTrue(command.CanUndo())
        self.assertTrue(command.GetName().startswith('Delete-'))

        self.assertTrue(self._sdFrame.commandProcessor.Submit(command))
        self.assertNotIn(server, self._sdFrame.umlDiagram.shapes)
        self.assertFalse(server.IsShown())
        self.assertNotIn(execution, serverLifeLine.executions)
        self.assertNotIn(execution, self._sdFrame.umlDiagram.shapes)
        self.assertNotIn(umlMessage, self._sdFrame.umlDiagram.shapes)
        self.assertNotIn(umlMessage.messageLabel, self._sdFrame.umlDiagram.shapes)
        self.assertNotIn(umlMessage, clientLifeLine.GetLines())
        self.assertNotIn(umlMessage, serverLifeLine.GetLines())

        self._sdFrame.commandProcessor.Undo()
        self.assertIn(server, self._sdFrame.umlDiagram.shapes)
        self.assertTrue(server.IsShown())
        self.assertIn(execution, serverLifeLine.executions)
        self.assertIn(execution, self._sdFrame.umlDiagram.shapes)
        self.assertIn(umlMessage, self._sdFrame.umlDiagram.shapes)
        self.assertIn(umlMessage.messageLabel, self._sdFrame.umlDiagram.shapes)
        self.assertIn(umlMessage, clientLifeLine.GetLines())
        self.assertIn(umlMessage, serverLifeLine.GetLines())

        self._sdFrame.commandProcessor.Redo()
        self.assertNotIn(server, self._sdFrame.umlDiagram.shapes)
        self.assertNotIn(execution, serverLifeLine.executions)
        self.assertNotIn(umlMessage, self._sdFrame.umlDiagram.shapes)

    def testDeleteSDCombinedFragmentUndoRedoAndZOrder(self):
        """
        Verify DeleteSDCombinedFragmentCommand removes the fragment and restores it behind lifelines on Undo.
        """
        client: UmlSDInstance = self._createInstance(name='Client', x=CLIENT_X)
        operands: SDInteractionOperands = SDInteractionOperands([
            SDInteractionOperand(guard='ok', startTimeStep=0, endTimeStep=1)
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

        command: DeleteSDCombinedFragmentCommand = DeleteSDCombinedFragmentCommand(
            partialName='Delete-',
            umlSDCombinedFragment=fragment,
            umlPubSubEngine=self._umlPubSubEngine
        )
        self.assertTrue(command.CanUndo())

        self.assertTrue(self._sdFrame.commandProcessor.Submit(command))
        self.assertNotIn(fragment, self._sdFrame.umlDiagram.shapes)
        self.assertFalse(fragment.IsShown())

        self._sdFrame.commandProcessor.Undo()
        self.assertIn(fragment, self._sdFrame.umlDiagram.shapes)
        self.assertTrue(fragment.IsShown())
        shapes: List[object] = list(self._sdFrame.umlDiagram.shapes)
        self.assertLess(shapes.index(fragment), shapes.index(client))

        self._sdFrame.commandProcessor.Redo()
        self.assertNotIn(fragment, self._sdFrame.umlDiagram.shapes)

    def testDeleteSDExecutionUndoRedo(self):
        """
        Verify DeleteSDExecutionCommand removes the execution bar and restores it on Undo.
        """
        server:         UmlSDInstance = self._createInstance(name='Server', x=SERVER_X)
        serverLifeLine: UmlSDLifeLine = server.umlSDLifeLine
        execution:      UmlSDExecution = UmlSDExecution(
            lifeLine=serverLifeLine,
            startY=EXEC_START_Y,
            endY=EXEC_END_Y
        )
        serverLifeLine.addExecution(execution=execution)

        command: DeleteSDExecutionCommand = DeleteSDExecutionCommand(
            partialName='Delete-',
            umlSDExecution=execution,
            umlPubSubEngine=self._umlPubSubEngine
        )
        self.assertTrue(command.CanUndo())

        self.assertTrue(self._sdFrame.commandProcessor.Submit(command))
        self.assertNotIn(execution, serverLifeLine.executions)
        self.assertNotIn(execution, self._sdFrame.umlDiagram.shapes)
        self.assertFalse(execution.IsShown())

        self._sdFrame.commandProcessor.Undo()
        self.assertIn(execution, serverLifeLine.executions)
        self.assertIn(execution, self._sdFrame.umlDiagram.shapes)
        self.assertTrue(execution.IsShown())

        self._sdFrame.commandProcessor.Redo()
        self.assertNotIn(execution, serverLifeLine.executions)
        self.assertNotIn(execution, self._sdFrame.umlDiagram.shapes)

    def testCutShapesPubSubSupportsAllSDShapeTypes(self):
        """
        Verify CUT_SHAPES pub/sub cuts UmlSDExecution, UmlSDCombinedFragment, and UmlSDInstance with Undo.
        """
        server:         UmlSDInstance  = self._createInstance(name='Server', x=SERVER_X)
        serverLifeLine: UmlSDLifeLine  = server.umlSDLifeLine
        execution:      UmlSDExecution = UmlSDExecution(
            lifeLine=serverLifeLine,
            startY=EXEC_START_Y,
            endY=EXEC_END_Y
        )
        serverLifeLine.addExecution(execution=execution)

        operands: SDInteractionOperands = SDInteractionOperands([
            SDInteractionOperand(guard='cond', startTimeStep=0, endTimeStep=1)
        ])
        fragment: UmlSDCombinedFragment = UmlSDCombinedFragment(
            operator=SDFragmentOperator.LOOP,
            operands=operands,
            x=FRAGMENT_X,
            y=FRAGMENT_Y,
            width=FRAGMENT_W,
            height=FRAGMENT_H
        )
        fragment.umlFrame = self._sdFrame
        self._sdFrame.umlDiagram.AddShape(fragment)
        fragment.Show(True)

        execution.Select(True)
        self._umlPubSubEngine.sendMessage(messageType=UmlMessageType.CUT_SHAPES, frameId=self._sdFrame.id)
        self.assertNotIn(execution, serverLifeLine.executions)

        fragment.Select(True)
        self._umlPubSubEngine.sendMessage(messageType=UmlMessageType.CUT_SHAPES, frameId=self._sdFrame.id)
        self.assertNotIn(fragment, self._sdFrame.umlDiagram.shapes)

        server.Select(True)
        self._umlPubSubEngine.sendMessage(messageType=UmlMessageType.CUT_SHAPES, frameId=self._sdFrame.id)
        self.assertNotIn(server, self._sdFrame.umlDiagram.shapes)

        self._sdFrame.commandProcessor.Undo()
        self.assertIn(server, self._sdFrame.umlDiagram.shapes)
        self._sdFrame.commandProcessor.Undo()
        self.assertIn(fragment, self._sdFrame.umlDiagram.shapes)
        self._sdFrame.commandProcessor.Undo()
        self.assertIn(execution, serverLifeLine.executions)


def suite() -> TestSuite:
    testSuite: TestSuite = TestSuite()
    testSuite.addTest(defaultTestLoader.loadTestsFromTestCase(testCaseClass=TestDeleteSDCommands))
    return testSuite


if __name__ == '__main__':
    unitTestMain()
