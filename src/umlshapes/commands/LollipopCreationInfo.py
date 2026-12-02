from dataclasses import dataclass

from umlmodel.Interface import Interfaces

from umlshapes.frames.ClassDiagramFrame import ClassDiagramFrame
from umlshapes.shapes.UmlClass import UmlClass
from umlshapes.types.UmlPosition import UmlPosition


@dataclass
class LollipopCreationInfo:
    """
    Data required by CommandCreateLollipopInterface to create and attach
    a lollipop interface to a requesting UmlClass.
    """
    requestingFrame:    ClassDiagramFrame
    requestingUmlClass: UmlClass
    interfaces:         Interfaces
    perimeterPoint:     UmlPosition
