from typing import Optional
from typing import cast
from unittest import TestSuite
from unittest import defaultTestLoader
from unittest import main as unitTestMain
from unittest.mock import MagicMock
from unittest.mock import patch

from codeallyadvanced.ui.UnitTestBaseW import UnitTestBaseW

from wx import Bitmap
from wx import MemoryDC
from wx.lib.ogl import OGLInitialize
from wx.lib.ogl import Shape

from umlmodel.SDInstance import SDInstance

from umlshapes.commands.CommandCreateSDCombinedFragment import CommandCreateSDCombinedFragment
from umlshapes.commands.CommandCreateSDCombinedFragment import DEFAULT_CONDITION_GUARD
from umlshapes.commands.CommandCreateSDCombinedFragment import DEFAULT_ELSE_GUARD
from umlshapes.commands.CommandCreateSDCombinedFragment import DEFAULT_FRAGMENT_WIDTH
from umlshapes.commands.CommandCreateSDCombinedFragment import DEFAULT_MULTI_OPERAND_HEIGHT
from umlshapes.commands.CommandCreateSDCombinedFragment import DEFAULT_SINGLE_OPERAND_HEIGHT
from umlshapes.frames.SequenceDiagramFrame import SequenceDiagramFrame
from umlshapes.pubsubengine.IUmlPubSubEngine import IUmlPubSubEngine
from umlshapes.pubsubengine.UmlPubSubEngine import UmlPubSubEngine
from umlshapes.sd.SDFragmentOperator import SDFragmentOperator
from umlshapes.sd.SDLayoutEngine import SDLayoutEngine
from umlshapes.sd.UmlSDCombinedFragment import UmlSDCombinedFragment
from umlshapes.sd.UmlSDInstance import UmlSDInstance
from umlshapes.sd.UmlSDLifeLine import UmlSDLifeLine
from umlshapes.types.UmlPosition import UmlPosition

PROMPT_METHOD_NAME:  str = '_promptForFragmentConfiguration'
FRAGMENT_CLICK_X:    int = 200
FRAGMENT_CLICK_Y:    int = 140
INSTANCE_CENTER_X:   int = 200
INSTANCE_CENTER_Y:   int = 50
LIFELINE_PROBE_Y:    int = 150
FRAGMENT_PROBE_X:    int = 110
FRAGMENT_PROBE_Y:    int = 150


class TestCommandCreateSDCombinedFragment(UnitTestBaseW):
    """
    Unit tests for CommandCreateSDCombinedFragment creation, default operands,
    Z-order placement, dialog cancellation, Undo, and Redo.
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

    def testCreateSingleOperandFragmentAndUndoRedo(self):
        """
        Verify LOOP fragment creation, Undo, and Redo without re-prompting the dialog.
        """
        command: CommandCreateSDCombinedFragment = CommandCreateSDCombinedFragment(
            umlFrame=self._sdFrame,
            umlPosition=UmlPosition(x=FRAGMENT_CLICK_X, y=FRAGMENT_CLICK_Y),
            operator=SDFragmentOperator.LOOP
        )

        promptMock: MagicMock
        with patch.object(
            CommandCreateSDCombinedFragment,
            PROMPT_METHOD_NAME,
            return_value=True
        ) as promptMock:
            submitted: bool = self._sdFrame.commandProcessor.Submit(command)
            self.assertTrue(submitted)
            self.assertEqual(1, promptMock.call_count)

            placedFragment: UmlSDCombinedFragment = cast(UmlSDCombinedFragment, command.fragment)
            self.assertIsNotNone(placedFragment)
            self.assertIn(placedFragment, self._sdFrame.umlDiagram.shapes)
            self.assertTrue(placedFragment.IsShown())
            self.assertEqual(SDFragmentOperator.LOOP, placedFragment.operator)
            self.assertEqual(1, len(placedFragment.operands))
            self.assertEqual(DEFAULT_CONDITION_GUARD, placedFragment.operands[0].guard)
            self.assertEqual(DEFAULT_FRAGMENT_WIDTH, placedFragment.size.width)
            self.assertEqual(DEFAULT_SINGLE_OPERAND_HEIGHT, placedFragment.size.height)

            self.assertTrue(self._sdFrame.commandProcessor.CanUndo())
            self._sdFrame.commandProcessor.Undo()
            self.assertNotIn(placedFragment, self._sdFrame.umlDiagram.shapes)
            self.assertFalse(placedFragment.IsShown())
            self.assertFalse(placedFragment.selected)

            self.assertTrue(self._sdFrame.commandProcessor.CanRedo())
            self._sdFrame.commandProcessor.Redo()
            self.assertIn(placedFragment, self._sdFrame.umlDiagram.shapes)
            self.assertTrue(placedFragment.IsShown())
            self.assertEqual(1, promptMock.call_count)

    def testCreateAltFragmentDefaultOperandsAndHeight(self):
        """
        Verify ALT fragment initializes two operands with condition/else guards and multi-operand height.
        """
        command: CommandCreateSDCombinedFragment = CommandCreateSDCombinedFragment(
            umlFrame=self._sdFrame,
            umlPosition=UmlPosition(x=FRAGMENT_CLICK_X, y=FRAGMENT_CLICK_Y),
            operator=SDFragmentOperator.ALT
        )

        with patch.object(CommandCreateSDCombinedFragment, PROMPT_METHOD_NAME, return_value=True):
            self.assertTrue(self._sdFrame.commandProcessor.Submit(command))

        placedFragment: UmlSDCombinedFragment = cast(UmlSDCombinedFragment, command.fragment)
        self.assertEqual(SDFragmentOperator.ALT, placedFragment.operator)
        self.assertEqual(2, len(placedFragment.operands))
        self.assertEqual(DEFAULT_CONDITION_GUARD, placedFragment.operands[0].guard)
        self.assertEqual(DEFAULT_ELSE_GUARD, placedFragment.operands[1].guard)
        self.assertEqual(DEFAULT_MULTI_OPERAND_HEIGHT, placedFragment.size.height)

    def testCreateParAndCriticalDefaultOperands(self):
        """
        Verify PAR and CRITICAL operators initialize expected default operand counts and empty guards.
        """
        parCommand: CommandCreateSDCombinedFragment = CommandCreateSDCombinedFragment(
            umlFrame=self._sdFrame,
            umlPosition=UmlPosition(x=FRAGMENT_CLICK_X, y=FRAGMENT_CLICK_Y),
            operator=SDFragmentOperator.PAR
        )
        criticalCommand: CommandCreateSDCombinedFragment = CommandCreateSDCombinedFragment(
            umlFrame=self._sdFrame,
            umlPosition=UmlPosition(x=FRAGMENT_CLICK_X, y=FRAGMENT_CLICK_Y),
            operator=SDFragmentOperator.CRITICAL
        )

        with patch.object(CommandCreateSDCombinedFragment, PROMPT_METHOD_NAME, return_value=True):
            self.assertTrue(self._sdFrame.commandProcessor.Submit(parCommand))
            self.assertTrue(self._sdFrame.commandProcessor.Submit(criticalCommand))

        parFragment: UmlSDCombinedFragment = cast(UmlSDCombinedFragment, parCommand.fragment)
        self.assertEqual(2, len(parFragment.operands))
        self.assertEqual('', parFragment.operands[0].guard)
        self.assertEqual('', parFragment.operands[1].guard)
        self.assertEqual(DEFAULT_MULTI_OPERAND_HEIGHT, parFragment.size.height)

        criticalFragment: UmlSDCombinedFragment = cast(UmlSDCombinedFragment, criticalCommand.fragment)
        self.assertEqual(1, len(criticalFragment.operands))
        self.assertEqual('', criticalFragment.operands[0].guard)
        self.assertEqual(DEFAULT_SINGLE_OPERAND_HEIGHT, criticalFragment.size.height)

    def testDialogCancelAbortsCommand(self):
        """
        Verify cancelling DlgEditCombinedFragment aborts submission and leaves no undoable command.
        """
        command: CommandCreateSDCombinedFragment = CommandCreateSDCombinedFragment(
            umlFrame=self._sdFrame,
            umlPosition=UmlPosition(x=FRAGMENT_CLICK_X, y=FRAGMENT_CLICK_Y),
            operator=SDFragmentOperator.OPT
        )

        with patch.object(CommandCreateSDCombinedFragment, PROMPT_METHOD_NAME, return_value=False):
            submitted: bool = self._sdFrame.commandProcessor.Submit(command)

        self.assertFalse(submitted)
        self.assertFalse(self._sdFrame.commandProcessor.CanUndo())
        self.assertIsNone(command.fragment)

    def testZOrderPositionedBehindLifelines(self):
        """
        Verify combined fragments are placed behind participant lifelines in Z-order.
        """
        instance: UmlSDInstance = UmlSDInstance(sdInstance=SDInstance('OrderService'))
        instance.umlFrame = self._sdFrame
        self._sdFrame.umlDiagram.AddShape(instance)
        instance.Move(MemoryDC(Bitmap(10, 10)), INSTANCE_CENTER_X, INSTANCE_CENTER_Y)
        instance.Show(True)

        command: CommandCreateSDCombinedFragment = CommandCreateSDCombinedFragment(
            umlFrame=self._sdFrame,
            umlPosition=UmlPosition(x=FRAGMENT_CLICK_X, y=FRAGMENT_CLICK_Y),
            operator=SDFragmentOperator.ALT
        )

        with patch.object(CommandCreateSDCombinedFragment, PROMPT_METHOD_NAME, return_value=True):
            self.assertTrue(self._sdFrame.commandProcessor.Submit(command))

        lifelineHit: Optional[Shape]
        lifelineHit, _attachment = self._sdFrame.FindShape(INSTANCE_CENTER_X, LIFELINE_PROBE_Y)
        self.assertIsInstance(lifelineHit, UmlSDLifeLine)

        fragmentHit: Optional[Shape]
        fragmentHit, _fragAttachment = self._sdFrame.FindShape(FRAGMENT_PROBE_X, FRAGMENT_PROBE_Y)
        self.assertIsInstance(fragmentHit, UmlSDCombinedFragment)

        placedFragment: UmlSDCombinedFragment = cast(UmlSDCombinedFragment, command.fragment)
        shapes:         list[Shape]           = list(self._sdFrame.umlDiagram.shapes)
        self.assertLess(shapes.index(placedFragment), shapes.index(instance))

    def testResolveHeaderBottomYWithAndWithoutInstances(self):
        """
        Verify _resolveHeaderBottomY falls back to SDLayoutParameters.startY when no instances exist,
        and uses the first instance lifeline top when an instance is present.
        """
        layoutEngine: SDLayoutEngine = SDLayoutEngine()
        command: CommandCreateSDCombinedFragment = CommandCreateSDCombinedFragment(
            umlFrame=self._sdFrame,
            umlPosition=UmlPosition(x=FRAGMENT_CLICK_X, y=FRAGMENT_CLICK_Y),
            operator=SDFragmentOperator.LOOP
        )

        self.assertEqual(layoutEngine.parameters.startY, command._resolveHeaderBottomY(layoutEngine=layoutEngine))

        instance: UmlSDInstance = UmlSDInstance(sdInstance=SDInstance('AuthService'))
        instance.umlFrame = self._sdFrame
        self._sdFrame.umlDiagram.AddShape(instance)
        instance.Move(MemoryDC(Bitmap(10, 10)), INSTANCE_CENTER_X, INSTANCE_CENTER_Y)
        instance.Show(True)

        expectedTopY: int = round(instance.umlSDLifeLine.rectangle.top)
        self.assertEqual(expectedTopY, command._resolveHeaderBottomY(layoutEngine=layoutEngine))


def suite() -> TestSuite:
    testSuite: TestSuite = TestSuite()
    testSuite.addTest(defaultTestLoader.loadTestsFromTestCase(testCaseClass=TestCommandCreateSDCombinedFragment))
    return testSuite


if __name__ == '__main__':
    unitTestMain()
