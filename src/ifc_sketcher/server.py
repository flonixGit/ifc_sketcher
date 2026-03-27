"""MCP server for IFC Sketcher.

Registers the following MCP tools:

- ``create_ifc_file``        – create a new IFC project file
- ``read_ifc_elements``      – read / query elements from an IFC file
- ``update_ifc_element``     – update attributes of an IFC element
- ``delete_ifc_element``     – delete an IFC element
- ``generate_ifc_from_dxf``  – generate an IFC file from 2-D DXF data
- ``visualize_ifc``          – textual visualisation of an IFC element or storey
- ``process_nlp_command``    – interpret a natural-language command and execute it
"""

from __future__ import annotations

import json
import sys
from typing import Any

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool

from .ifc_crud import (
    create_ifc_file,
    delete_ifc_element,
    generate_from_dxf,
    read_ifc_elements,
    update_ifc_element,
    visualize_element,
)
from .models import IFCOperationResult, NLPParseResult
from .nlp_parser import parse_nlp_command

# ---------------------------------------------------------------------------
# Server instance
# ---------------------------------------------------------------------------

app = Server("ifc-sketcher")


# ---------------------------------------------------------------------------
# Tool definitions
# ---------------------------------------------------------------------------

_TOOLS: list[Tool] = [
    Tool(
        name="create_ifc_file",
        description="Create a new IFC project file with optional building stories.",
        inputSchema={
            "type": "object",
            "properties": {
                "file_path": {"type": "string", "description": "Destination path for the new .ifc file"},
                "project_name": {"type": "string", "description": "Human-readable project name", "default": "New Project"},
                "num_stories": {"type": "integer", "description": "Number of building stories to create", "default": 1, "minimum": 1},
            },
            "required": ["file_path"],
        },
    ),
    Tool(
        name="read_ifc_elements",
        description="Read and optionally filter elements from an IFC file.",
        inputSchema={
            "type": "object",
            "properties": {
                "file_path": {"type": "string", "description": "Path to the .ifc file"},
                "entity_type": {"type": "string", "description": "Optional IFC entity type filter, e.g. 'IfcWall'"},
                "storey_name": {"type": "string", "description": "Optional building storey name filter"},
            },
            "required": ["file_path"],
        },
    ),
    Tool(
        name="update_ifc_element",
        description="Update attributes of an IFC element identified by its Express ID.",
        inputSchema={
            "type": "object",
            "properties": {
                "file_path": {"type": "string", "description": "Path to the .ifc file"},
                "element_id": {"type": "integer", "description": "Express ID of the element to update"},
                "attributes": {"type": "object", "description": "Key/value pairs of attributes to update"},
            },
            "required": ["file_path", "element_id", "attributes"],
        },
    ),
    Tool(
        name="delete_ifc_element",
        description="Delete an IFC element by its Express ID.",
        inputSchema={
            "type": "object",
            "properties": {
                "file_path": {"type": "string", "description": "Path to the .ifc file"},
                "element_id": {"type": "integer", "description": "Express ID of the element to delete"},
            },
            "required": ["file_path", "element_id"],
        },
    ),
    Tool(
        name="generate_ifc_from_dxf",
        description="Generate an IFC file from 2-D DXF data.",
        inputSchema={
            "type": "object",
            "properties": {
                "dxf_path": {"type": "string", "description": "Path to the source DXF file"},
                "ifc_output_path": {"type": "string", "description": "Destination path for the generated .ifc file"},
                "num_stories": {"type": "integer", "description": "Number of stories to generate", "default": 1, "minimum": 1},
            },
            "required": ["dxf_path", "ifc_output_path"],
        },
    ),
    Tool(
        name="visualize_ifc",
        description="Produce a textual visualisation of an IFC element or storey.",
        inputSchema={
            "type": "object",
            "properties": {
                "file_path": {"type": "string", "description": "Path to the .ifc file"},
                "storey_name": {"type": "string", "description": "Building storey name to visualise"},
                "element_id": {"type": "integer", "description": "Element Express ID to visualise"},
            },
            "required": ["file_path"],
        },
    ),
    Tool(
        name="process_nlp_command",
        description=(
            "Interpret a natural-language command and execute the corresponding IFC operation. "
            "Supports commands such as: 'List all rooms on the first floor', "
            "'Update the wall thickness in the living room to 20 cm', "
            "'Delete the window in room 101'."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "command": {"type": "string", "description": "Natural-language command string"},
                "file_path": {"type": "string", "description": "Path to the .ifc file to operate on"},
            },
            "required": ["command", "file_path"],
        },
    ),
]


# ---------------------------------------------------------------------------
# Handlers
# ---------------------------------------------------------------------------


@app.list_tools()
async def list_tools() -> list[Tool]:
    """Return the list of available MCP tools."""
    return _TOOLS


@app.call_tool()
async def call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
    """Dispatch an MCP tool call to the appropriate handler."""
    result = _dispatch(name, arguments)
    return [TextContent(type="text", text=json.dumps(result.model_dump(), indent=2))]


# ---------------------------------------------------------------------------
# Tool dispatcher
# ---------------------------------------------------------------------------


def _dispatch(name: str, args: dict[str, Any]) -> IFCOperationResult:
    """Route *name* to the corresponding CRUD function and return the result."""
    if name == "create_ifc_file":
        return create_ifc_file(
            file_path=args["file_path"],
            project_name=args.get("project_name", "New Project"),
            num_stories=int(args.get("num_stories", 1)),
        )

    if name == "read_ifc_elements":
        return read_ifc_elements(
            file_path=args["file_path"],
            entity_type=args.get("entity_type"),
            storey_name=args.get("storey_name"),
        )

    if name == "update_ifc_element":
        return update_ifc_element(
            file_path=args["file_path"],
            element_id=int(args["element_id"]),
            attributes=args["attributes"],
        )

    if name == "delete_ifc_element":
        return delete_ifc_element(
            file_path=args["file_path"],
            element_id=int(args["element_id"]),
        )

    if name == "generate_ifc_from_dxf":
        return generate_from_dxf(
            dxf_path=args["dxf_path"],
            ifc_output_path=args["ifc_output_path"],
            num_stories=int(args.get("num_stories", 1)),
        )

    if name == "visualize_ifc":
        return visualize_element(
            file_path=args["file_path"],
            storey_name=args.get("storey_name"),
            element_id=args.get("element_id"),
        )

    if name == "process_nlp_command":
        return _handle_nlp(args["command"], args["file_path"])

    return IFCOperationResult(success=False, message=f"Unknown tool: '{name}'")


def _handle_nlp(command: str, file_path: str) -> IFCOperationResult:
    """Parse *command* with the NLP parser and execute the inferred operation."""
    parsed: NLPParseResult = parse_nlp_command(command)

    cmd = parsed.command_type.value

    if cmd in ("create", "generate"):
        return create_ifc_file(file_path=file_path)

    if cmd in ("read", "list"):
        return read_ifc_elements(
            file_path=file_path,
            entity_type=parsed.entity_type,
            storey_name=parsed.storey_name,
        )

    if cmd == "update":
        if parsed.element_id is None:
            # No specific element – try to list matching elements for context
            return read_ifc_elements(
                file_path=file_path,
                entity_type=parsed.entity_type,
                storey_name=parsed.storey_name,
            )
        return update_ifc_element(
            file_path=file_path,
            element_id=parsed.element_id,
            attributes=parsed.attributes,
        )

    if cmd == "delete":
        if parsed.element_id is None:
            return IFCOperationResult(
                success=False,
                message="Could not determine which element to delete. Please specify an element ID.",
            )
        return delete_ifc_element(file_path=file_path, element_id=parsed.element_id)

    if cmd == "visualize":
        return visualize_element(
            file_path=file_path,
            storey_name=parsed.storey_name,
            element_id=parsed.element_id,
        )

    return IFCOperationResult(
        success=False,
        message=f"Command not understood: '{command}'. Parsed intent: {parsed.command_type.value}.",
    )


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def main() -> None:
    """Run the MCP server over stdio (default transport)."""
    import asyncio

    async def _run() -> None:
        async with stdio_server() as (read_stream, write_stream):
            await app.run(read_stream, write_stream, app.create_initialization_options())

    asyncio.run(_run())


if __name__ == "__main__":
    main()
