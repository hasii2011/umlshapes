
from typing import cast

from unittest import TestSuite
from unittest import defaultTestLoader
from unittest import main as unitTestMain

from codeallyadvanced.ui.UnitTestBaseW import UnitTestBaseW

from wx.lib.ogl import OGLInitialize

from umlshapes.commands.CommandCreateSDInstance import CommandCreateSDInstance
from umlshapes.commands.CommandCreateSDInstance import DEFAULT_INSTANCE_PREFIX

from umlshapes.frames.SequenceDiagramFrame import SequenceDiagramFrame

from umlshapes.preferences.UmlPreferences import UmlPreferences

from umlshapes.pubsubengine.UmlPubSubEngine import UmlPubSubEngine
from umlshapes.pubsubengine.IUmlPubSubEngine import IUmlPubSubEngine


from umlshapes.sd.UmlSDInstance import UmlSDInstance
from umlshapes.types.UmlPosition import UmlPosition

from umlshapes.sd.eventhandlers.UmlSdInstanceEventHandler import UmlSdInstanceEventHandler

INSTANCE_X_POSITION:  int = 200
INSTANCE_Y_POSITION:  int = 120
CUSTOM_INSTANCE_NAME: str = 'OrderService'


class TestCommandCreateSDInstance(UnitTestBaseW):
    """
    Unit tests for CommandCreateSDInstance creation, naming, Undo, and Redo.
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
        self._umlPreferences:  UmlPreferences       = UmlPreferences()

    def tearDown(self):
        super().tearDown()

    def testCreateWithDefaultName(self):
        """
        Verify CommandCreateSDInstance creates an UmlSDInstance with default name and places it on the frame.
        """
        initialCount: int                     = CommandCreateSDInstance.instanceCount
        umlPosition:  UmlPosition             = UmlPosition(x=INSTANCE_X_POSITION, y=INSTANCE_Y_POSITION)
        command:      CommandCreateSDInstance = CommandCreateSDInstance(
            umlFrame=self._sdFrame,
            umlPosition=umlPosition,
            umlPubSubEngine=self._umlPubSubEngine
        )

        expectedCount: int = initialCount + 1
        self.assertEqual(expectedCount, CommandCreateSDInstance.instanceCount)
        self.assertEqual(f'Create SDInstance-{expectedCount}', command.GetName())
        self.assertIsNone(command.umlSDInstance)

        submitted: bool = self._sdFrame.commandProcessor.Submit(command)
        self.assertTrue(submitted)

        umlSDInstance: UmlSDInstance | None = command.umlSDInstance
        self.assertIsNotNone(umlSDInstance)
        placedInstance: UmlSDInstance = cast(UmlSDInstance, umlSDInstance)

        self.assertEqual(f'{DEFAULT_INSTANCE_PREFIX}{expectedCount}', placedInstance.sdInstance.instanceName)
        self.assertIn(placedInstance, self._sdFrame.umlDiagram.shapes)
        self.assertTrue(placedInstance.IsShown())
        self.assertEqual(INSTANCE_X_POSITION, placedInstance.position.x)
        self.assertEqual(self._umlPreferences.instanceYPosition, placedInstance.position.y)

        eventHandler: object = placedInstance.GetEventHandler()
        self.assertIsInstance(eventHandler, UmlSdInstanceEventHandler)
        assert isinstance(eventHandler, UmlSdInstanceEventHandler)
        sdHandler: UmlSdInstanceEventHandler = eventHandler
        self.assertIs(self._umlPubSubEngine, sdHandler.umlPubSubEngine)

    def testCreateWithCustomName(self):
        """
        Verify CommandCreateSDInstance preserves an explicitly supplied instanceName.
        """
        umlPosition: UmlPosition             = UmlPosition(x=INSTANCE_X_POSITION, y=INSTANCE_Y_POSITION)
        command:     CommandCreateSDInstance = CommandCreateSDInstance(
            umlFrame=self._sdFrame,
            umlPosition=umlPosition,
            umlPubSubEngine=self._umlPubSubEngine,
            instanceName=CUSTOM_INSTANCE_NAME
        )

        submitted: bool = self._sdFrame.commandProcessor.Submit(command)
        self.assertTrue(submitted)

        placedInstance: UmlSDInstance = cast(UmlSDInstance, command.umlSDInstance)
        self.assertEqual(CUSTOM_INSTANCE_NAME, placedInstance.sdInstance.instanceName)

    def testUndoAndRedo(self):
        """
        Verify Undo removes the UmlSDInstance and Redo restores the same instance.
        """
        umlPosition: UmlPosition             = UmlPosition(x=INSTANCE_X_POSITION, y=INSTANCE_Y_POSITION)
        command:     CommandCreateSDInstance = CommandCreateSDInstance(
            umlFrame=self._sdFrame,
            umlPosition=umlPosition,
            umlPubSubEngine=self._umlPubSubEngine,
            instanceName=CUSTOM_INSTANCE_NAME
        )

        self._sdFrame.commandProcessor.Submit(command)
        placedInstance: UmlSDInstance = cast(UmlSDInstance, command.umlSDInstance)

        self.assertTrue(self._sdFrame.commandProcessor.CanUndo())
        self._sdFrame.commandProcessor.Undo()

        self.assertNotIn(placedInstance, self._sdFrame.umlDiagram.shapes)
        self.assertFalse(placedInstance.IsShown())

        self.assertTrue(self._sdFrame.commandProcessor.CanRedo())
        self._sdFrame.commandProcessor.Redo()

        self.assertIn(placedInstance, self._sdFrame.umlDiagram.shapes)
        self.assertTrue(placedInstance.IsShown())
        self.assertIs(placedInstance, command.umlSDInstance)

    def testTimeStampProperty(self):
        """
        Verify timeStamp returns an integer microsecond value.
        """
        umlPosition: UmlPosition             = UmlPosition(x=INSTANCE_X_POSITION, y=INSTANCE_Y_POSITION)
        command:     CommandCreateSDInstance = CommandCreateSDInstance(
            umlFrame=self._sdFrame,
            umlPosition=umlPosition,
            umlPubSubEngine=self._umlPubSubEngine
        )

        self.assertIsInstance(command.timeStamp, int)


def suite() -> TestSuite:
    testSuite: TestSuite = TestSuite()
    testSuite.addTest(defaultTestLoader.loadTestsFromTestCase(testCaseClass=TestCommandCreateSDInstance))
    return testSuite


if __name__ == '__main__':
    unitTestMain()
