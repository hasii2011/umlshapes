from logging import Logger
from logging import getLogger

from wx import Command
from wx import ID_OK

from umlmodel.Interface import Interface
from umlmodel.Interface import Interfaces
from umlmodel.ModelTypes import ClassName

from umlshapes.UmlDiagram import UmlDiagram

from umlshapes.commands.LollipopCreationInfo import LollipopCreationInfo

from umlshapes.dialogs.DlgEditInterface import DlgEditInterface

from umlshapes.frames.ClassDiagramFrame import ClassDiagramFrame

from umlshapes.links.UmlLollipopInterface import UmlLollipopInterface
from umlshapes.links.eventhandlers.UmlLollipopInterfaceEventHandler import UmlLollipopInterfaceEventHandler

from umlshapes.preferences.UmlPreferences import UmlPreferences

from umlshapes.pubsubengine.IUmlPubSubEngine import IUmlPubSubEngine

from umlshapes.shapes.UmlClass import UmlClass

from umlshapes.types.Common import AttachmentSide
from umlshapes.types.UmlPosition import UmlPosition

from umlshapes.utils.ShapeRelationshipUtils import ShapeRelationshipUtils


class CommandCreateLollipopInterface(Command):
    """
    Command to create, configure via DlgEditInterface, and attach an
    UmlLollipopInterface to a requesting UmlClass. Supports Undo and Redo.
    """
    interfaceCount: int = 0

    def __init__(self, umlPubSubEngine: IUmlPubSubEngine, creationInfo: LollipopCreationInfo):
        """
        Args:
            umlPubSubEngine: The pub/sub engine for dialog and event routing.
            creationInfo:    Creation context including frame, class, interfaces, and perimeter point.
        """
        name: str = f'Lollipop{CommandCreateLollipopInterface.interfaceCount}'
        super().__init__(canUndo=True, name=name)

        self.logger:           Logger           = getLogger(__name__)
        self._name:            str              = name
        self._umlPubSubEngine: IUmlPubSubEngine = umlPubSubEngine

        self._creationInfo: LollipopCreationInfo = creationInfo

        self._umlPreferences:    UmlPreferences       = UmlPreferences()
        self._dialogConfirmed:   bool                 = False
        self._addedNewInterface: bool                 = False
        self._prototypeLollipop: UmlLollipopInterface = self._createLollipopInterface()

    @property
    def prototypeLollipop(self) -> UmlLollipopInterface:
        return self._prototypeLollipop

    def GetName(self) -> str:
        return self._name

    def CanUndo(self) -> bool:
        return True

    def Do(self) -> bool:
        """
        Present DlgEditInterface on initial execution and add the lollipop interface
        to the diagram on confirmation. Re-adds directly on Redo without re-prompting.
        """
        requestingFrame: ClassDiagramFrame = self._creationInfo.requestingFrame
        interfaces:      Interfaces        = self._creationInfo.interfaces

        if self._dialogConfirmed is False:
            prototypeInterface: Interface = self._prototypeLollipop.modelInterface
            interfaces.append(prototypeInterface)
            with DlgEditInterface(
                parent=requestingFrame,
                lollipopInterface=self._prototypeLollipop,
                umlPubSubEngine=self._umlPubSubEngine,
                interfaces=interfaces
            ) as dlg:
                if dlg.ShowModal() != ID_OK:
                    if prototypeInterface in interfaces:
                        interfaces.remove(prototypeInterface)
                    return False
            self._dialogConfirmed = True
            if self._prototypeLollipop.modelInterface is not prototypeInterface:
                if prototypeInterface in interfaces:
                    interfaces.remove(prototypeInterface)
            else:
                self._addedNewInterface = True

        if self._addedNewInterface and self._prototypeLollipop.modelInterface not in interfaces:
            interfaces.append(self._prototypeLollipop.modelInterface)

        diagram: UmlDiagram = requestingFrame.umlDiagram
        diagram.AddShape(self._prototypeLollipop)
        self._prototypeLollipop.Show(show=True)
        self.logger.info(f'UmlInterface added: {self._prototypeLollipop}')

        requestingFrame.refresh()
        return True

    def Undo(self) -> bool:
        """
        Remove the lollipop interface from the diagram.
        """
        self.logger.info(f'Undo create {self._prototypeLollipop}')
        interfaces: Interfaces = self._creationInfo.interfaces
        if self._addedNewInterface and self._prototypeLollipop.modelInterface in interfaces:
            interfaces.remove(self._prototypeLollipop.modelInterface)

        self._creationInfo.requestingFrame.umlDiagram.RemoveShape(self._prototypeLollipop)
        self._prototypeLollipop.Show(show=False)
        self._creationInfo.requestingFrame.refresh()

        return True

    def _createLollipopInterface(self) -> UmlLollipopInterface:
        """
        Construct and wire the prototype UmlLollipopInterface from creationInfo.
        """
        creationInfo:       LollipopCreationInfo = self._creationInfo
        requestingFrame:    ClassDiagramFrame    = creationInfo.requestingFrame
        requestingUmlClass: UmlClass             = creationInfo.requestingUmlClass
        perimeterPoint:     UmlPosition          = creationInfo.perimeterPoint

        interfaceName: str = f'{self._umlPreferences.defaultNameInterface}{CommandCreateLollipopInterface.interfaceCount}'
        CommandCreateLollipopInterface.interfaceCount += 1

        interface: Interface = Interface(interfaceName)
        interface.addImplementor(ClassName(requestingUmlClass.modelClass.name))

        umlLollipopInterface: UmlLollipopInterface = UmlLollipopInterface(interface=interface)
        umlLollipopInterface.attachedTo            = requestingUmlClass

        attachmentSide: AttachmentSide      = ShapeRelationshipUtils.attachmentSide(
            x=perimeterPoint.x,
            y=perimeterPoint.y,
            rectangle=requestingUmlClass.rectangle
        )
        umlLollipopInterface.attachmentSide = attachmentSide
        umlLollipopInterface.lineCentum     = ShapeRelationshipUtils.computeLineCentum(
            attachmentSide=attachmentSide,
            umlPosition=perimeterPoint,
            rectangle=requestingUmlClass.rectangle
        )

        self.logger.debug(f'{umlLollipopInterface.attachmentSide=} {umlLollipopInterface.lineCentum=}')

        umlLollipopInterface.umlFrame = requestingFrame

        eventHandler: UmlLollipopInterfaceEventHandler = UmlLollipopInterfaceEventHandler(
            lollipopInterface=umlLollipopInterface
        )
        umlLollipopInterface.SetEventHandler(eventHandler)

        return umlLollipopInterface
