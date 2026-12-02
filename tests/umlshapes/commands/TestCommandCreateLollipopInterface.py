from unittest import TestSuite
from unittest import defaultTestLoader
from unittest import main as unitTestMain
from unittest.mock import MagicMock
from unittest.mock import patch

from codeallyadvanced.ui.UnitTestBaseW import UnitTestBaseW

from wx import ID_CANCEL
from wx import ID_OK
from wx.lib.ogl import OGLInitialize

from umlmodel.Class import Class
from umlmodel.Interface import Interfaces
from umlmodel.ModelTypes import ClassName

from umlshapes.commands.CommandCreateLollipopInterface import CommandCreateLollipopInterface
from umlshapes.commands.LollipopCreationInfo import LollipopCreationInfo
from umlshapes.frames.ClassDiagramFrame import ClassDiagramFrame
from umlshapes.links.UmlLollipopInterface import UmlLollipopInterface
from umlshapes.links.eventhandlers.UmlLollipopInterfaceEventHandler import UmlLollipopInterfaceEventHandler
from umlshapes.preferences.UmlPreferences import UmlPreferences
from umlshapes.pubsubengine.IUmlPubSubEngine import IUmlPubSubEngine
from umlshapes.pubsubengine.UmlPubSubEngine import UmlPubSubEngine
from umlshapes.shapes.UmlClass import UmlClass
from umlshapes.types.UmlPosition import UmlPosition

DLG_EDIT_INTERFACE_TARGET: str = 'umlshapes.commands.CommandCreateLollipopInterface.DlgEditInterface'
CLASS_POSITION_X:          int = 150
CLASS_POSITION_Y:          int = 150
TEST_CLASS_NAME:           str = 'OrderProcessor'


class TestCommandCreateLollipopInterface(UnitTestBaseW):
    """
    Unit tests for CommandCreateLollipopInterface creation, dialog confirmation/cancellation, Undo, and Redo.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()

    def setUp(self):
        super().setUp()
        OGLInitialize()
        self._umlPubSubEngine:   IUmlPubSubEngine  = UmlPubSubEngine()
        self._classDiagramFrame: ClassDiagramFrame = ClassDiagramFrame(
            parent=self._listeningWindow,
            umlPubSubEngine=self._umlPubSubEngine
        )
        self._umlPreferences: UmlPreferences = UmlPreferences()
        self._umlClass: UmlClass = self._createTestUmlClass()

    def tearDown(self):
        super().tearDown()

    def _createTestUmlClass(self) -> UmlClass:
        modelClass: Class = Class(name=ClassName(TEST_CLASS_NAME))
        umlClass:   UmlClass = UmlClass(modelClass=modelClass)
        umlClass.umlFrame = self._classDiagramFrame
        umlClass.position = UmlPosition(x=CLASS_POSITION_X, y=CLASS_POSITION_Y)
        self._classDiagramFrame.umlDiagram.AddShape(umlClass)
        umlClass.Show(True)
        return umlClass

    def _buildCreationInfo(self, interfaces: Interfaces) -> LollipopCreationInfo:
        perimeterPoint: UmlPosition = UmlPosition(
            x=self._umlClass.rectangle.right,
            y=self._umlClass.rectangle.top + (self._umlClass.size.height // 2)
        )
        return LollipopCreationInfo(
            requestingFrame=self._classDiagramFrame,
            requestingUmlClass=self._umlClass,
            interfaces=interfaces,
            perimeterPoint=perimeterPoint
        )

    def testCreateAndDoWithOkAndUndoRedo(self):
        """
        Verify CommandCreateLollipopInterface creates, adds on ID_OK, and supports Undo/Redo.
        """
        initialCount: int                  = CommandCreateLollipopInterface.interfaceCount
        interfaces:   Interfaces           = Interfaces([])
        creationInfo: LollipopCreationInfo = self._buildCreationInfo(interfaces=interfaces)

        command: CommandCreateLollipopInterface = CommandCreateLollipopInterface(
            umlPubSubEngine=self._umlPubSubEngine,
            creationInfo=creationInfo
        )

        self.assertEqual(f'Lollipop{initialCount}', command.GetName())
        self.assertTrue(command.CanUndo())
        self.assertEqual(initialCount + 1, CommandCreateLollipopInterface.interfaceCount)
        self.assertEqual(0, len(interfaces))

        lollipop: UmlLollipopInterface = command.prototypeLollipop
        self.assertIs(self._umlClass, lollipop.attachedTo)
        self.assertIs(self._classDiagramFrame, lollipop.umlFrame)
        self.assertIsInstance(lollipop.GetEventHandler(), UmlLollipopInterfaceEventHandler)
        self.assertEqual(
            f'{self._umlPreferences.defaultNameInterface}{initialCount}',
            lollipop.modelInterface.name
        )
        self.assertIn(ClassName(TEST_CLASS_NAME), lollipop.modelInterface.implementors)

        mockDlgClass: MagicMock
        with patch(DLG_EDIT_INTERFACE_TARGET) as mockDlgClass:
            mockDlgClass.return_value.__enter__.return_value.ShowModal.return_value = ID_OK
            submitted: bool = self._classDiagramFrame.commandProcessor.Submit(command)

            self.assertTrue(submitted)
            self.assertEqual(1, mockDlgClass.call_count)
            self.assertEqual(1, len(interfaces))
            self.assertIn(lollipop, self._classDiagramFrame.umlDiagram.shapes)
            self.assertTrue(lollipop.IsShown())

            self.assertTrue(self._classDiagramFrame.commandProcessor.CanUndo())
            self._classDiagramFrame.commandProcessor.Undo()
            self.assertEqual(0, len(interfaces))
            self.assertNotIn(lollipop, self._classDiagramFrame.umlDiagram.shapes)
            self.assertFalse(lollipop.IsShown())

            self.assertTrue(self._classDiagramFrame.commandProcessor.CanRedo())
            self._classDiagramFrame.commandProcessor.Redo()
            self.assertEqual(1, mockDlgClass.call_count)
            self.assertEqual(1, len(interfaces))
            self.assertIn(lollipop, self._classDiagramFrame.umlDiagram.shapes)
            self.assertTrue(lollipop.IsShown())

    def testDialogCancelAbortsSubmission(self):
        """
        Verify cancelling DlgEditInterface aborts command submission and does not add the shape.
        """
        interfaces:   Interfaces           = Interfaces([])
        creationInfo: LollipopCreationInfo = self._buildCreationInfo(interfaces=interfaces)
        command: CommandCreateLollipopInterface = CommandCreateLollipopInterface(
            umlPubSubEngine=self._umlPubSubEngine,
            creationInfo=creationInfo
        )

        mockDlgClass: MagicMock
        with patch(DLG_EDIT_INTERFACE_TARGET) as mockDlgClass:
            mockDlgClass.return_value.__enter__.return_value.ShowModal.return_value = ID_CANCEL
            submitted: bool = self._classDiagramFrame.commandProcessor.Submit(command)

        self.assertFalse(submitted)
        self.assertFalse(self._classDiagramFrame.commandProcessor.CanUndo())
        self.assertEqual(0, len(interfaces))
        self.assertNotIn(command.prototypeLollipop, self._classDiagramFrame.umlDiagram.shapes)


def suite() -> TestSuite:
    testSuite: TestSuite = TestSuite()
    testSuite.addTest(defaultTestLoader.loadTestsFromTestCase(testCaseClass=TestCommandCreateLollipopInterface))
    return testSuite


if __name__ == '__main__':
    unitTestMain()
