from typing import Protocol
from typing import Optional

from dataclasses import dataclass
from dataclasses import field

from logging import Logger
from logging import getLogger

from wx import ClientDC

from umlshapes.ShapeTypes import UmlSDInstances
from umlshapes.ShapeTypes import UmlSDMessages
from umlshapes.ShapeTypes import UmlSDExecutions
from umlshapes.ShapeTypes import UmlSDCombinedFragments
from umlshapes.ShapeTypes import umlSDInstancesFactory
from umlshapes.ShapeTypes import umlSDMessagesFactory
from umlshapes.ShapeTypes import umlSDExecutionsFactory
from umlshapes.ShapeTypes import umlSDCombinedFragmentsFactory

from umlshapes.frames.SequenceDiagramFrame import SequenceDiagramFrame
from umlshapes.pubsubengine.IUmlPubSubEngine import IUmlPubSubEngine
from umlshapes.types.UmlPosition import UmlPosition
from umlshapes.sd.UmlSDCombinedFragment import UmlSDCombinedFragment
from umlshapes.sd.UmlSDExecution import UmlSDExecution
from umlshapes.sd.UmlSDInstance import UmlSDInstance
from umlshapes.sd.UmlSDLifeLine import UmlSDLifeLine
from umlshapes.sd.UmlSDMessage import UmlSDMessage
from umlshapes.sd.eventhandlers.UmlSDCombinedFragmentEventHandler import UmlSDCombinedFragmentEventHandler
from umlshapes.sd.eventhandlers.UmlSDExecutionEventHandler import UmlSDExecutionEventHandler
from umlshapes.sd.eventhandlers.UmlSDMessageEventHandler import UmlSDMessageEventHandler
from umlshapes.sd.eventhandlers.UmlSdInstanceEventHandler import UmlSdInstanceEventHandler


class ISDShapesProvider(Protocol):
    """
    Protocol defining the sequence diagram shape collections required for canvas layout.
    Any object providing these attributes satisfies this protocol at compile time.
    """
    umlSDInstances:         UmlSDInstances
    umlSDMessages:          UmlSDMessages
    umlSDExecutions:        UmlSDExecutions
    umlSDCombinedFragments: UmlSDCombinedFragments


@dataclass
class SDShapes:
    """
    Standalone data container implementing ISDShapesProvider
    for unit tests or callers creating shapes manually.
    """
    umlSDInstances:         UmlSDInstances         = field(default_factory=umlSDInstancesFactory)
    umlSDMessages:          UmlSDMessages          = field(default_factory=umlSDMessagesFactory)
    umlSDExecutions:        UmlSDExecutions        = field(default_factory=umlSDExecutionsFactory)
    umlSDCombinedFragments: UmlSDCombinedFragments = field(default_factory=umlSDCombinedFragmentsFactory)


class SequenceDiagramLayout:
    """
    Handles layout and event handler binding for Sequence Diagram shapes on canvas.
    """

    def __init__(self, umlPubSubEngine: IUmlPubSubEngine):
        """
        Args:
            umlPubSubEngine: The pub-sub event engine for diagram interactions
        """
        self.logger:            Logger           = getLogger(__name__)
        self._umlPubSubEngine: IUmlPubSubEngine = umlPubSubEngine

    def layout(self, diagramFrame: SequenceDiagramFrame, shapesProvider: ISDShapesProvider):
        """
        Positions and registers all sequence diagram elements on the canvas.

        Args:
            diagramFrame:   The SequenceDiagramFrame canvas
            shapesProvider: Any object providing sequence diagram shape collections
        """
        self.layoutSDCombinedFragments(diagramFrame=diagramFrame, umlSDCombinedFragments=shapesProvider.umlSDCombinedFragments)
        self.layoutSDInstances(diagramFrame=diagramFrame, umlSDInstances=shapesProvider.umlSDInstances)
        self.layoutSDMessages(diagramFrame=diagramFrame, umlSDMessages=shapesProvider.umlSDMessages)
        self.layoutSDExecutions(umlSDExecutions=shapesProvider.umlSDExecutions)

    def layoutSDInstances(self, diagramFrame: SequenceDiagramFrame, umlSDInstances: UmlSDInstances):
        """
        Positions participant instances on the canvas and attaches event handlers.

        Args:
            diagramFrame:   The SequenceDiagramFrame canvas
            umlSDInstances: The collection of UmlSDInstance objects to layout
        """
        dc: ClientDC = ClientDC(diagramFrame)
        diagramFrame.PrepareDC(dc)

        for umlSDInstance in umlSDInstances:
            savedPosition: UmlPosition = umlSDInstance.position
            umlSDInstance.umlFrame = diagramFrame
            diagramFrame.umlDiagram.AddShape(umlSDInstance)
            umlSDInstance.Show(True)

            totalHeight: int = int(umlSDInstance.GetHeight())
            totalWidth:  int = int(umlSDInstance.GetWidth())
            centerX:     int = savedPosition.x + (totalWidth // 2)
            centerY:     int = savedPosition.y + (totalHeight // 2)
            umlSDInstance.Move(dc, centerX, centerY)

            eventHandler: UmlSdInstanceEventHandler = UmlSdInstanceEventHandler(
                umlSdInstance=umlSDInstance,
                previousEventHandler=umlSDInstance.GetEventHandler()
            )
            eventHandler.umlPubSubEngine = self._umlPubSubEngine
            umlSDInstance.SetEventHandler(eventHandler)

    def layoutSDMessages(self, diagramFrame: SequenceDiagramFrame, umlSDMessages: UmlSDMessages):
        """
        Positions messages between lifelines on canvas and attaches event handlers.

        Args:
            diagramFrame:  The SequenceDiagramFrame canvas
            umlSDMessages: The collection of UmlSDMessage objects to layout
        """
        dc: ClientDC = ClientDC(diagramFrame)
        diagramFrame.PrepareDC(dc)

        for umlSDMessage in umlSDMessages:
            umlSDMessage.umlFrame = diagramFrame
            diagramFrame.umlDiagram.AddShape(umlSDMessage)
            umlSDMessage.Show(True)

            sourceLifeLine: Optional[UmlSDLifeLine] = umlSDMessage.GetFrom()
            destLifeLine:   Optional[UmlSDLifeLine] = umlSDMessage.GetTo()

            if sourceLifeLine is not None:
                sourceLifeLine.addMessage(umlSDMessage=umlSDMessage, destinationLifeLine=destLifeLine)
            else:
                if destLifeLine is not None:
                    destLifeLine.addMessage(umlSDMessage=umlSDMessage)

            umlSDMessage.fromY = umlSDMessage.fromY
            umlSDMessage.toY   = umlSDMessage.toY
            umlSDMessage.updateMessage()
            umlSDMessage.OnMoveLink(dc=dc)

            eventHandler: UmlSDMessageEventHandler = UmlSDMessageEventHandler(
                umlSDMessage=umlSDMessage,
                previousEventHandler=umlSDMessage.GetEventHandler()
            )
            eventHandler.umlPubSubEngine = self._umlPubSubEngine
            umlSDMessage.SetEventHandler(eventHandler)

    def layoutSDExecutions(self, umlSDExecutions: UmlSDExecutions):
        """
        Attaches execution bars to their respective lifelines.

        Args:
            umlSDExecutions: The collection of UmlSDExecution objects to layout
        """
        for umlSDExecution in umlSDExecutions:
            umlSDExecution.lifeLine.addExecution(execution=umlSDExecution)

            eventHandler: UmlSDExecutionEventHandler = UmlSDExecutionEventHandler(
                umlSDExecution=umlSDExecution,
                previousEventHandler=umlSDExecution.GetEventHandler()
            )
            eventHandler.umlPubSubEngine = self._umlPubSubEngine
            umlSDExecution.SetEventHandler(eventHandler)

    def layoutSDCombinedFragments(self, diagramFrame: SequenceDiagramFrame, umlSDCombinedFragments: UmlSDCombinedFragments):
        """
        Adds combined fragments to the canvas and attaches event handlers.

        Args:
            diagramFrame:           The SequenceDiagramFrame canvas
            umlSDCombinedFragments: The collection of UmlSDCombinedFragment objects to layout
        """
        for umlSDCombinedFragment in umlSDCombinedFragments:
            umlSDCombinedFragment.umlFrame = diagramFrame
            diagramFrame.umlDiagram.AddShape(umlSDCombinedFragment)
            umlSDCombinedFragment.Show(True)

            eventHandler: UmlSDCombinedFragmentEventHandler = UmlSDCombinedFragmentEventHandler(
                umlSDCombinedFragment=umlSDCombinedFragment,
                previousEventHandler=umlSDCombinedFragment.GetEventHandler()
            )
            eventHandler.umlPubSubEngine = self._umlPubSubEngine
            umlSDCombinedFragment.SetEventHandler(eventHandler)
