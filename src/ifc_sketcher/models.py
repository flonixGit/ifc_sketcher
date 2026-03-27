"""Pydantic models for IFC Sketcher requests and responses."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------


class IFCEntityType(str, Enum):
    """Supported high-level IFC entity categories."""

    WALL = "IfcWall"
    WINDOW = "IfcWindow"
    DOOR = "IfcDoor"
    SPACE = "IfcSpace"
    SLAB = "IfcSlab"
    COLUMN = "IfcColumn"
    BEAM = "IfcBeam"
    STAIR = "IfcStair"
    BUILDING_STOREY = "IfcBuildingStorey"
    SANITARY_TERMINAL = "IfcSanitaryTerminal"
    FURNISHING_ELEMENT = "IfcFurnishingElement"


class NLPCommandType(str, Enum):
    """Intent types produced by the NLP parser."""

    CREATE = "create"
    READ = "read"
    UPDATE = "update"
    DELETE = "delete"
    GENERATE = "generate"
    VISUALIZE = "visualize"
    LIST = "list"
    UNKNOWN = "unknown"


# ---------------------------------------------------------------------------
# Request models
# ---------------------------------------------------------------------------


class CreateIFCFileRequest(BaseModel):
    """Request to create a new, empty IFC project file."""

    file_path: str = Field(..., description="Absolute or relative path for the new .ifc file")
    project_name: str = Field(default="New Project", description="Name of the IFC project")
    num_stories: int = Field(default=1, ge=1, description="Number of building stories to create")


class ReadIFCFileRequest(BaseModel):
    """Request to read / query elements from an IFC file."""

    file_path: str = Field(..., description="Path to the .ifc file to read")
    entity_type: str | None = Field(
        default=None,
        description="Optional IFC entity type filter (e.g. 'IfcWall', 'IfcSpace')",
    )
    storey_name: str | None = Field(default=None, description="Optional building storey filter")


class UpdateIFCElementRequest(BaseModel):
    """Request to update attributes of an IFC element."""

    file_path: str = Field(..., description="Path to the .ifc file")
    element_id: int = Field(..., description="Express ID of the element to update")
    attributes: dict[str, Any] = Field(..., description="Attribute key/value pairs to update")


class DeleteIFCElementRequest(BaseModel):
    """Request to delete an IFC element by its Express ID."""

    file_path: str = Field(..., description="Path to the .ifc file")
    element_id: int = Field(..., description="Express ID of the element to delete")


class GenerateFromDXFRequest(BaseModel):
    """Request to generate an IFC file from 2-D DXF data."""

    dxf_path: str = Field(..., description="Path to the source DXF file")
    ifc_output_path: str = Field(..., description="Destination path for the generated .ifc file")
    num_stories: int = Field(default=1, ge=1, description="Number of stories to generate")


class VisualizeRequest(BaseModel):
    """Request to produce a textual visualisation of an IFC element or storey."""

    file_path: str = Field(..., description="Path to the .ifc file")
    storey_name: str | None = Field(default=None, description="Building storey to visualise")
    element_id: int | None = Field(default=None, description="Element Express ID to visualise")


class NLPCommandRequest(BaseModel):
    """Raw natural-language command to be parsed and executed."""

    command: str = Field(..., description="Natural-language command string")
    file_path: str = Field(..., description="Path to the .ifc file to operate on")


# ---------------------------------------------------------------------------
# Response models
# ---------------------------------------------------------------------------


class IFCElementInfo(BaseModel):
    """Serialisable information about a single IFC element."""

    id: int
    type: str
    name: str | None = None
    description: str | None = None
    attributes: dict[str, Any] = Field(default_factory=dict)


class IFCOperationResult(BaseModel):
    """Generic result returned by CRUD operations."""

    success: bool
    message: str
    data: list[IFCElementInfo] | dict[str, Any] | None = None


class NLPParseResult(BaseModel):
    """Structured representation of a parsed NLP command."""

    command_type: NLPCommandType
    entity_type: str | None = None
    storey_name: str | None = None
    element_id: int | None = None
    attributes: dict[str, Any] = Field(default_factory=dict)
    raw_command: str = ""
