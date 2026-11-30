from logging import Logger
from logging import getLogger

from datetime import datetime

from wx import Command
from wx import ClientDC

from umlmodel.SDInstance import SDInstance

from umlshapes.frames.SequenceDiagramFrame import SequenceDiagramFrame
from umlshapes.preferences.UmlPreferences import UmlPreferences
from umlshapes.pubsubengine.IUmlPubSubEngine import IUmlPubSubEngine
from umlshapes.sd.UmlSDInstance import UmlSDInstance
from umlshapes.sd.eventhandlers.UmlSdInstanceEventHandler import UmlSdInstanceEventHandler
from umlshapes.types.UmlPosition import UmlPosition

DEFAULT_INSTANCE_PREFIX: str = 'Instance'


class CommandCreateSDInstance(Command):
    """
    Command to create and place an UmlSDInstance on a SequenceDiagramFrame.
    Supports Undo and Redo.
    """
    instanceCount: int = 0

    def __init__(self,
                 umlFrame:        SequenceDiagramFrame,
                 umlPosition:     UmlPosition,
                 umlPubSubEngine: IUmlPubSubEngine,
                 instanceName:    str | None = None
                 ):
        """
        Args:
            umlFrame:        The sequence diagram frame canvas
            umlPosition:     Position clicked by the user
            umlPubSubEngine: The pub/sub engine for event routing
            instanceName:    Optional name, defaults to 'Instance<N>'
        """
        CommandCreateSDInstance.instanceCount += 1
        name: str = f'Create SDInstance-{CommandCreateSDInstance.instanceCount}'
        super().__init__(canUndo=True, name=name)

        self.logger: Logger = getLogger(__name__)

        self._umlFrame:        SequenceDiagramFrame = umlFrame
        self._umlPosition:     UmlPosition          = umlPosition
        self._umlPubSubEngine: IUmlPubSubEngine     = umlPubSubEngine
        self._umlPreferences:  UmlPreferences       = UmlPreferences()

        if instanceName is None:
            self._instanceName: str = f'{DEFAULT_INSTANCE_PREFIX}{CommandCreateSDInstance.instanceCount}'
        else:
            self._instanceName = instanceName

        self._umlSDInstance: UmlSDInstance | None = None

    @property
    def timeStamp(self) -> int:
        dt: datetime = datetime.now()
        return dt.microsecond

    @property
    def umlSDInstance(self) -> UmlSDInstance | None:
        return self._umlSDInstance

    def Do(self) -> bool:
        """
        Place the sequence diagram instance on the frame canvas.
        """
        umlSDInstance: UmlSDInstance
        if self._umlSDInstance is None:
            sdInstance: SDInstance = SDInstance()
            sdInstance.instanceName = self._instanceName

            umlSDInstance = UmlSDInstance(sdInstance=sdInstance)
            self._umlSDInstance = umlSDInstance
        else:
            umlSDInstance = self._umlSDInstance

        umlSDInstance.umlFrame       = self._umlFrame

        instanceY:   int         = self._umlPreferences.instanceYPosition
        umlPosition: UmlPosition = UmlPosition(x=self._umlPosition.x, y=instanceY)

        dc: ClientDC = ClientDC(self._umlFrame)
        self._umlFrame.PrepareDC(dc)

        centerX: int
        centerY: int
        centerX, centerY = umlSDInstance.computeCenterXY(umlPosition)
        umlSDInstance.Move(dc, centerX, centerY)

        umlSDInstance.SetCanvas(self._umlFrame)
        umlSDInstance.position = umlPosition

        self._umlFrame.umlDiagram.AddShape(umlSDInstance)
        umlSDInstance.Show(True)

        eventHandler: UmlSdInstanceEventHandler = UmlSdInstanceEventHandler(
            umlSdInstance=umlSDInstance,
            previousEventHandler=umlSDInstance.GetEventHandler()
        )
        eventHandler.umlPubSubEngine = self._umlPubSubEngine
        umlSDInstance.SetEventHandler(eventHandler)

        self._umlFrame.refresh()
        self.logger.info(f'Created SDInstance {umlSDInstance.id} at ({self._umlPosition.x}, {instanceY})')
        return True

    def Undo(self) -> bool:
        """
        Remove the sequence diagram instance from the frame canvas.
        """
        if self._umlSDInstance is not None:
            self._umlFrame.umlDiagram.RemoveShape(self._umlSDInstance)
            self._umlSDInstance.Show(False)
            self._umlFrame.refresh()
            self.logger.info(f'Undo created SDInstance {self._umlSDInstance.id}')
        return True
