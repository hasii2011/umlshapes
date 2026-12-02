
from typing import List
from typing import cast
from typing import NewType
from typing import Sequence
from typing import TYPE_CHECKING

from logging import Logger
from logging import getLogger

from copy import deepcopy

from functools import singledispatch

from wx import OK
from wx import ID_OK
from wx import ICON_ERROR

from wx import MessageDialog

from umlmodel.Actor import Actor
from umlmodel.Class import Class
from umlmodel.Link import Links
from umlmodel.Note import Note
from umlmodel.Text import Text
from umlmodel.UseCase import UseCase
from umlmodel.UmlModelBase import UmlModelBase
from umlmodel.LinkedObject import LinkedObject

from umlshapes.utils.IDUtil import IDUtil

from umlshapes.commands.ActorCutCommand import ActorCutCommand
from umlshapes.commands.ActorPasteCommand import ActorPasteCommand
from umlshapes.commands.BaseCutCommand import BaseCutCommand
from umlshapes.commands.ClassCutCommand import ClassCutCommand
from umlshapes.commands.ClassPasteCommand import ClassPasteCommand
from umlshapes.commands.DeleteLinkCommand import DeleteLinkCommand
from umlshapes.commands.NoteCutCommand import NoteCutCommand
from umlshapes.commands.NotePasteCommand import NotePasteCommand
from umlshapes.commands.TextCutCommand import TextCutCommand
from umlshapes.commands.TextPasteCommand import TextPasteCommand
from umlshapes.commands.UseCaseCutCommand import UseCaseCutCommand
from umlshapes.commands.UseCasePasteCommand import UseCasePasteCommand

from umlshapes.preferences.UmlPreferences import UmlPreferences

from umlshapes.pubsubengine.IUmlPubSubEngine import IUmlPubSubEngine
from umlshapes.pubsubengine.UmlMessageType import UmlMessageType

from umlshapes.types.DeltaXY import DeltaXY
from umlshapes.types.UmlPosition import UmlPosition

if TYPE_CHECKING:
    from wx.lib.ogl import Shape
    from umlshapes.frames.UmlFrame import UmlFrame
    from umlshapes.ShapeTypes import UmlShapes
    from umlshapes.ShapeTypes import UmlShapeGenre

ModelObjects = NewType('ModelObjects', List[UmlModelBase])

@singledispatch
def createCutCommand(_umlShape: 'UmlShapeGenre') -> BaseCutCommand:
    raise NotImplementedError("Unsupported type")


class UmlFrameOperationsListener:

    def __init__(self, umlFrame: 'UmlFrame', umlPubSubEngine: IUmlPubSubEngine):

        from umlshapes.frames.UmlFrame import UmlFrame

        self.logger: Logger = getLogger(__name__)

        self._umlFrame:        UmlFrame         = umlFrame
        self._umlPubSubEngine: IUmlPubSubEngine = umlPubSubEngine

        self._preferences:     UmlPreferences   = UmlPreferences()

        self._clipboard: ModelObjects = ModelObjects([])            # will be re-created at every copy

        self._setupListeners(umlFrame=umlFrame)

    def _setupListeners(self, umlFrame: 'UmlFrame'):
        """

        """
        from umlshapes.frames.ClassDiagramFrame import ClassDiagramFrame
        from umlshapes.frames.UseCaseDiagramFrame import UseCaseDiagramFrame

        self._umlPubSubEngine.subscribe(messageType=UmlMessageType.UNDO, frameId=umlFrame.id, listener=self._undoListener)
        self._umlPubSubEngine.subscribe(messageType=UmlMessageType.REDO, frameId=umlFrame.id, listener=self._redoListener)

        self._umlPubSubEngine.subscribe(messageType=UmlMessageType.CUT_SHAPES,   frameId=umlFrame.id, listener=self._cutShapesListener)
        self._umlPubSubEngine.subscribe(messageType=UmlMessageType.COPY_SHAPES,  frameId=umlFrame.id, listener=self._copyShapesListener)
        self._umlPubSubEngine.subscribe(messageType=UmlMessageType.PASTE_SHAPES, frameId=umlFrame.id, listener=self._pasteShapesListener)

        self._umlPubSubEngine.subscribe(messageType=UmlMessageType.SELECT_ALL_SHAPES, frameId=umlFrame.id, listener=self._selectAllShapesListener)

        self._umlPubSubEngine.subscribe(messageType=UmlMessageType.EDIT_NOTE, frameId=umlFrame.id, listener=self._editNoteListener)
        self._umlPubSubEngine.subscribe(messageType=UmlMessageType.EDIT_TEXT, frameId=umlFrame.id, listener=self._editTextListener)

        if isinstance(umlFrame, ClassDiagramFrame) or isinstance(umlFrame, UseCaseDiagramFrame):
            self._umlPubSubEngine.subscribe(messageType=UmlMessageType.SHAPE_MOVING, frameId=umlFrame.id, listener=self._shapeMovingListener)
            self._umlPubSubEngine.subscribe(messageType=UmlMessageType.EDIT_CLASS,   frameId=umlFrame.id, listener=self._editClassListener)

        if isinstance(umlFrame, UseCaseDiagramFrame):
            self._umlPubSubEngine.subscribe(messageType=UmlMessageType.EDIT_USE_CASE, frameId=umlFrame.id, listener=self._editUseCaseListener)
            self._umlPubSubEngine.subscribe(messageType=UmlMessageType.EDIT_ACTOR,    frameId=umlFrame.id, listener=self._editActorListener)

    def _undoListener(self):
        self._umlFrame.commandProcessor.Undo()
        self._umlFrame.frameModified = True

    def _redoListener(self):
        self._umlFrame.commandProcessor.Redo()
        self._umlFrame.frameModified = True

    def _cutShapesListener(self):
        """
        We don't need to copy anything to the clipboard.  The cut commands
        know how to recreate them.  Notice we pass the full UML Shape to the command
        for direct removal
        """
        selectedShapes: UmlShapes = self._umlFrame.selectedShapes
        if len(selectedShapes) == 0:
            with MessageDialog(parent=None, message='No shapes selected', caption='', style=OK | ICON_ERROR) as dlg:
                dlg.ShowModal()
        else:
            self._cutShapes(selectedShapes)

    def _copyShapesListener(self):
        """
        Only copy the model objects to the clipboard.  Paste can then recreate them
        """

        selectedShapes: UmlShapes = self._umlFrame.selectedShapes
        if len(selectedShapes) == 0:
            with MessageDialog(parent=None, message='No shapes selected', caption='', style=OK | ICON_ERROR) as dlg:
                dlg.ShowModal()
        else:
            self._copyToInternalClipboard(selectedShapes=selectedShapes)

            self._umlPubSubEngine.sendMessage(messageType=UmlMessageType.UPDATE_APPLICATION_STATUS,
                                              frameId=self._umlFrame.id,
                                              message=f'Copied {len(self._clipboard)} shapes')

    def _pasteShapesListener(self):
        """
        We don't do links

        Assumes that the model objects are deep copies and that the ID has been made unique

        """
        self.logger.info(f'Pasting {len(self._clipboard)} shapes')

        # Get the objects out of the internal clipboard and let the appropriate command process them
        pasteStart:   UmlPosition = self._preferences.pasteStart
        pasteDeltaXY: DeltaXY     = self._preferences.pasteDeltaXY
        x: int = pasteStart.x
        y: int = pasteStart.y
        numbObjectsPasted: int = 0
        for clipboardObject in self._clipboard:

            umlModelBase: UmlModelBase = clipboardObject

            if isinstance(umlModelBase, Class):
                classPasteCommand: ClassPasteCommand = ClassPasteCommand(umlModelBase=umlModelBase,
                                                                         umlPosition=UmlPosition(x=x, y=y),
                                                                         umlFrame=self._umlFrame,
                                                                         umlPubSubEngine=self._umlPubSubEngine
                                                                         )
                self._umlFrame.commandProcessor.Submit(classPasteCommand)

                self._umlPubSubEngine.sendMessage(messageType=UmlMessageType.FRAME_MODIFIED, frameId=self._umlFrame.id, modifiedFrameId=self._umlFrame.id)
            elif isinstance(umlModelBase, Actor):
                actorPasteCommand: ActorPasteCommand = ActorPasteCommand(umlModelBase=umlModelBase,
                                                                         umlPosition=UmlPosition(x=x, y=y),
                                                                         umlFrame=self._umlFrame,
                                                                         umlPubSubEngine=self._umlPubSubEngine
                                                                         )
                self._umlFrame.commandProcessor.Submit(actorPasteCommand)
            elif isinstance(umlModelBase, Note):
                notePasteCommand: NotePasteCommand = NotePasteCommand(umlModelBase=umlModelBase,
                                                                      umlPosition=UmlPosition(x=x, y=y),
                                                                      umlFrame=self._umlFrame,
                                                                      umlPubSubEngine=self._umlPubSubEngine
                                                                      )
                self._umlFrame.commandProcessor.Submit(notePasteCommand)
            elif isinstance(umlModelBase, Text):
                textPasteCommand: TextPasteCommand = TextPasteCommand(umlModelBase=umlModelBase,
                                                                      umlPosition=UmlPosition(x=x, y=y),
                                                                      umlFrame=self._umlFrame,
                                                                      umlPubSubEngine=self._umlPubSubEngine
                                                                      )
                self._umlFrame.commandProcessor.Submit(textPasteCommand)
            elif isinstance(umlModelBase, UseCase):
                useCasePasteCommand: UseCasePasteCommand = UseCasePasteCommand(umlModelBase=umlModelBase,
                                                                               umlPosition=UmlPosition(x=x, y=y),
                                                                               umlFrame=self._umlFrame,
                                                                               umlPubSubEngine=self._umlPubSubEngine
                                                                               )
                self._umlFrame.commandProcessor.Submit(useCasePasteCommand)

            else:
                continue

            numbObjectsPasted += 1
            x += pasteDeltaXY.deltaX
            y += pasteDeltaXY.deltaY

        self.frameModified = True
        self._umlPubSubEngine.sendMessage(messageType=UmlMessageType.UPDATE_APPLICATION_STATUS,
                                          frameId=self._umlFrame.id,
                                          message=f'Pasted {len(self._clipboard)} shape')

    def _selectAllShapesListener(self):

        from umlshapes.ShapeTypes import UmlShapeGenre
        from umlshapes.ShapeTypes import UmlLinkGenre
        from umlshapes.sd.UmlSDMessage import UmlSDMessage

        for shape in self._umlFrame.umlDiagram.shapes:
            if isinstance(shape, UmlShapeGenre) is True or isinstance(shape, UmlLinkGenre) is True or isinstance(shape, UmlSDMessage) is True:
                shape.selected = True

        self._umlFrame.refresh()

    def _shapeMovingListener(self, deltaXY: DeltaXY):
        """
        The move master is sending the message;  We don't need to move it

        Args:
            deltaXY:
        """
        self._umlFrame.moveSelectedShapes(deltaXY=deltaXY)

    def _editClassListener(self, modelClass: Class):
        """
        This handles the case when a new UML Class is created

        Args:
            modelClass:

        """
        from umlshapes.frames.ClassDiagramFrame import ClassDiagramFrame
        from umlshapes.dialogs.umlclass.DlgEditClass import DlgEditClass

        self.logger.debug(f"Edit: {modelClass}")
        umlFrame: ClassDiagramFrame = cast(ClassDiagramFrame, self._umlFrame)
        with DlgEditClass(umlFrame, umlPubSubEngine=self._umlPubSubEngine, modelClass=modelClass) as dlg:
            if dlg.ShowModal() == ID_OK:
                umlFrame.refresh()
                umlFrame.frameModified = True

    def _editNoteListener(self, modelNote: Note):
        """
        This handles the case when a new UML Note is created

        Args:

            modelNote:
        """
        from umlshapes.dialogs.DlgEditNote import DlgEditNote

        umlFrame = self._umlFrame

        with DlgEditNote(umlFrame, note=modelNote) as dlg:
            if dlg.ShowModal() == ID_OK:
                umlFrame.refresh()
                umlFrame.frameModified = True

    def _editTextListener(self, modelText: Text):
        """
        This handles the case when a new UML Text is created

        Args:
            modelText:

        """
        from umlshapes.dialogs.DlgEditText import DlgEditText

        umlFrame = self._umlFrame

        with DlgEditText(umlFrame, text=modelText) as dlg:
            if dlg.ShowModal() == ID_OK:
                umlFrame.refresh()
                umlFrame.frameModified = True

    def _editUseCaseListener(self, modelUseCase: UseCase):
        from umlshapes.dialogs.DlgEditUseCase import DlgEditUseCase

        umlFrame = self._umlFrame

        with DlgEditUseCase(umlFrame, useCaseName=modelUseCase.name) as dlg:
            if dlg.ShowModal() == ID_OK:
                modelUseCase.name = dlg.useCaseName
                umlFrame.refresh()
                umlFrame.frameModified = True

    def _editActorListener(self, modelActor: Actor):
        from umlshapes.dialogs.DlgEditActor import DlgEditActor

        umlFrame = self._umlFrame

        with DlgEditActor(umlFrame, actorName=modelActor.name) as dlg:
            if dlg.ShowModal() == ID_OK:
                modelActor.name = dlg.actorName
                umlFrame.refresh()
                umlFrame.frameModified = True

    def _cutShapes(self, selectedShapes: Sequence['Shape']):

        from umlshapes.links.UmlAggregation import UmlAggregation
        from umlshapes.links.UmlAssociation import UmlAssociation
        from umlshapes.links.UmlComposition import UmlComposition
        from umlshapes.links.UmlInheritance import UmlInheritance
        from umlshapes.links.UmlInterface import UmlInterface
        from umlshapes.links.UmlNoteLink import UmlNoteLink

        from umlshapes.shapes.UmlClass import UmlClass
        from umlshapes.shapes.UmlNote import UmlNote
        from umlshapes.shapes.UmlActor import UmlActor
        from umlshapes.shapes.UmlText import UmlText
        from umlshapes.shapes.UmlUseCase import UmlUseCase

        @createCutCommand.register
        def classCutCommand(umlShape: UmlClass) -> ClassCutCommand:
            cutCommand: ClassCutCommand = ClassCutCommand(umlClass=umlShape,
                                                          umlPosition=umlShape.position,
                                                          umlFrame=self._umlFrame,
                                                          umlPubSubEngine=self._umlPubSubEngine
                                                          )
            return cutCommand

        @createCutCommand.register
        def noteCutCommand(umlShape: UmlNote) -> NoteCutCommand:
            cutCommand: NoteCutCommand = NoteCutCommand(umlNote=umlShape,
                                                        umlPosition=umlShape.position,
                                                        umlFrame=self._umlFrame,
                                                        umlPubSubEngine=self._umlPubSubEngine
                                                        )
            return cutCommand

        @createCutCommand.register
        def actorCutCommand(umlShape: UmlActor) -> ActorCutCommand:

            cutCommand: ActorCutCommand = ActorCutCommand(umlActor=umlShape,
                                                          umlPosition=umlShape.position,
                                                          umlFrame=self._umlFrame,
                                                          umlPubSubEngine=self._umlPubSubEngine
                                                          )
            return cutCommand

        @createCutCommand.register
        def textCutCommand(umlText: UmlText) -> TextCutCommand:
            cutCommand: TextCutCommand = TextCutCommand(umlText=umlText,
                                                        umlPosition=umlText.position,
                                                        umlFrame=self._umlFrame,
                                                        umlPubSubEngine=self._umlPubSubEngine
                                                        )
            return cutCommand

        @createCutCommand.register
        def useCaseCutCommand(umlUseCase: UmlUseCase) -> UseCaseCutCommand:
            cutCommand: UseCaseCutCommand = UseCaseCutCommand(umlUseCase=umlUseCase,
                                                              umlPosition=umlUseCase.position,
                                                              umlFrame=self._umlFrame,
                                                              umlPubSubEngine=self._umlPubSubEngine
                                                              )

            return cutCommand

        self._copyToInternalClipboard(selectedShapes=selectedShapes)  # In case we want to paste them back

        from wx.lib.ogl import Shape

        from umlshapes.commands.DeleteSDCombinedFragmentCommand import DeleteSDCombinedFragmentCommand
        from umlshapes.commands.DeleteSDExecutionCommand import DeleteSDExecutionCommand
        from umlshapes.commands.DeleteSDInstanceCommand import DeleteSDInstanceCommand
        from umlshapes.commands.DeleteSDMessageCommand import DeleteSDMessageCommand
        from umlshapes.sd.UmlSDCombinedFragment import UmlSDCombinedFragment
        from umlshapes.sd.UmlSDExecution import UmlSDExecution
        from umlshapes.sd.UmlSDInstance import UmlSDInstance
        from umlshapes.sd.UmlSDMessage import UmlSDMessage
        from umlshapes.sd.UmlSDMessageLabel import UmlSDMessageLabel

        for shape in selectedShapes:
            if isinstance(shape, (UmlActor, UmlClass, UmlNote, UmlText, UmlUseCase)):
                self._umlFrame.commandProcessor.Submit(createCutCommand(shape))
            elif isinstance(shape, (UmlInheritance, UmlInterface, UmlAssociation, UmlComposition, UmlAggregation, UmlNoteLink)):
                deleteLinkCommand: DeleteLinkCommand = DeleteLinkCommand(partialName='Delete-', umlLink=shape, umlPubSubEngine=self._umlPubSubEngine)
                self._umlFrame.commandProcessor.Submit(deleteLinkCommand)
            elif isinstance(shape, UmlSDMessage):
                deleteSDMessageCommand: DeleteSDMessageCommand = DeleteSDMessageCommand(
                    partialName='Delete-',
                    umlSDMessage=shape,
                    umlPubSubEngine=self._umlPubSubEngine
                )
                self._umlFrame.commandProcessor.Submit(deleteSDMessageCommand)
            elif isinstance(shape, UmlSDMessageLabel):
                parentShape: Shape | None = shape.parent
                if isinstance(parentShape, UmlSDMessage):
                    deleteSDMessageCommand = DeleteSDMessageCommand(
                        partialName='Delete-',
                        umlSDMessage=parentShape,
                        umlPubSubEngine=self._umlPubSubEngine
                    )
                    self._umlFrame.commandProcessor.Submit(deleteSDMessageCommand)
            elif isinstance(shape, UmlSDInstance):
                deleteSDInstanceCommand: DeleteSDInstanceCommand = DeleteSDInstanceCommand(
                    partialName='Delete-',
                    umlSDInstance=shape,
                    umlPubSubEngine=self._umlPubSubEngine
                )
                self._umlFrame.commandProcessor.Submit(deleteSDInstanceCommand)
            elif isinstance(shape, UmlSDCombinedFragment):
                deleteSDCombinedFragmentCommand: DeleteSDCombinedFragmentCommand = DeleteSDCombinedFragmentCommand(
                    partialName='Delete-',
                    umlSDCombinedFragment=shape,
                    umlPubSubEngine=self._umlPubSubEngine
                )
                self._umlFrame.commandProcessor.Submit(deleteSDCombinedFragmentCommand)
            elif isinstance(shape, UmlSDExecution):
                deleteSDExecutionCommand: DeleteSDExecutionCommand = DeleteSDExecutionCommand(
                    partialName='Delete-',
                    umlSDExecution=shape,
                    umlPubSubEngine=self._umlPubSubEngine
                )
                self._umlFrame.commandProcessor.Submit(deleteSDExecutionCommand)
            else:
                assert False, f'Now do I delete this: shape={type(shape).__name__}'
        self._umlFrame.frameModified = True

        self._umlPubSubEngine.sendMessage(messageType=UmlMessageType.UPDATE_APPLICATION_STATUS,
                                          frameId=self._umlFrame.id,
                                          message=f'Cut {len(self._clipboard)} shapes')

    def _copyToInternalClipboard(self, selectedShapes: Sequence['Shape']):
        """
        Makes a copy of the selected shape's data model and puts in our
        internal clipboard

        First clears the internal clipboard and then fills it up

        Args:
            selectedShapes:   The selected shapes

        """
        from umlmodel.SDMessage import SDMessage
        from umlshapes.shapes.UmlClass import UmlClass
        from umlshapes.shapes.UmlNote import UmlNote
        from umlshapes.shapes.UmlActor import UmlActor
        from umlshapes.shapes.UmlUseCase import UmlUseCase
        from umlshapes.shapes.UmlText import UmlText
        from umlshapes.sd.UmlSDMessage import UmlSDMessage

        self._clipboard = ModelObjects([])

        # put a copy of the model instances in the clipboard
        for umlShape in selectedShapes:
            linkedObject: LinkedObject = cast(LinkedObject, None)   # noqa

            if isinstance(umlShape, UmlClass):
                linkedObject = deepcopy(umlShape.modelClass)
            elif isinstance(umlShape, UmlNote):
                linkedObject = deepcopy(umlShape.modelNote)
            elif isinstance(umlShape, UmlActor):
                linkedObject = deepcopy(umlShape.modelActor)
            elif isinstance(umlShape, UmlUseCase):
                linkedObject = deepcopy(umlShape.modelUseCase)
            elif isinstance(umlShape, UmlText):
                umlText: UmlText = umlShape
                text:    Text    = deepcopy(umlText.modelText)
                self._clipboard.append(text)
            elif isinstance(umlShape, UmlSDMessage):
                sdMessage: SDMessage = deepcopy(umlShape.sdMessage)
                self._clipboard.append(sdMessage)
            else:
                self.logger.warning(f'Unhandled copy of shape {type(umlShape).__name__}')

            if linkedObject is not None:
                linkedObject.id = IDUtil.getID()
                linkedObject.links = Links([])  # we don't want to copy the links
                self._clipboard.append(linkedObject)
