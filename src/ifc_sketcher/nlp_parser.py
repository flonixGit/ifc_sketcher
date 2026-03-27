"""Keyword-based NLP parser that converts natural-language commands into structured actions."""

from __future__ import annotations

import re
from typing import Any

from .models import NLPCommandType, NLPParseResult


# ---------------------------------------------------------------------------
# Keyword maps
# ---------------------------------------------------------------------------

_COMMAND_KEYWORDS: dict[NLPCommandType, list[str]] = {
    NLPCommandType.GENERATE: ["generate", "create from", "import from", "build from"],
    NLPCommandType.CREATE: ["create", "add", "new", "make", "insert"],
    NLPCommandType.READ: ["read", "get", "show", "display", "find", "fetch"],
    NLPCommandType.LIST: ["list", "enumerate", "what are", "which rooms", "all rooms"],
    NLPCommandType.UPDATE: ["update", "change", "modify", "set", "edit", "replace", "resize"],
    NLPCommandType.DELETE: ["delete", "remove", "erase", "drop"],
    NLPCommandType.VISUALIZE: ["visualize", "visualise", "render", "view", "preview", "show alternative"],
}

# Map common NLP words to IFC entity types
_ENTITY_KEYWORDS: dict[str, str] = {
    "wall": "IfcWall",
    "walls": "IfcWall",
    "window": "IfcWindow",
    "windows": "IfcWindow",
    "door": "IfcDoor",
    "doors": "IfcDoor",
    "room": "IfcSpace",
    "rooms": "IfcSpace",
    "space": "IfcSpace",
    "spaces": "IfcSpace",
    "slab": "IfcSlab",
    "floor": "IfcSlab",
    "column": "IfcColumn",
    "beam": "IfcBeam",
    "stair": "IfcStair",
    "stairs": "IfcStair",
    "story": "IfcBuildingStorey",
    "storey": "IfcBuildingStorey",
    "stories": "IfcBuildingStorey",
    "storeys": "IfcBuildingStorey",
    "sink": "IfcSanitaryTerminal",
    "sinks": "IfcSanitaryTerminal",
    "toilet": "IfcSanitaryTerminal",
    "bath": "IfcSanitaryTerminal",
    "bathroom": "IfcSpace",
    "mirror": "IfcFurnishingElement",
    "furniture": "IfcFurnishingElement",
}

# Ordinal → integer for storey references
_ORDINALS: dict[str, int] = {
    "first": 1, "1st": 1,
    "second": 2, "2nd": 2,
    "third": 3, "3rd": 3,
    "fourth": 4, "4th": 4,
    "fifth": 5, "5th": 5,
}


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def parse_nlp_command(command: str) -> NLPParseResult:
    """Parse a natural-language *command* and return a :class:`NLPParseResult`.

    The parser uses simple keyword matching; it does **not** call any external
    NLP service.

    Args:
        command: Raw natural-language command string.

    Returns:
        A :class:`NLPParseResult` with the inferred intent and parameters.

    Examples::

        >>> result = parse_nlp_command("List all rooms on the first floor.")
        >>> result.command_type
        <NLPCommandType.LIST: 'list'>
        >>> result.entity_type
        'IfcSpace'
        >>> result.storey_name
        'Story 1'
    """
    text = command.lower().strip()

    command_type = _detect_command_type(text)
    entity_type = _detect_entity_type(text)
    storey_name = _detect_storey(text)
    element_id = _detect_element_id(text)
    attributes = _detect_attributes(text)

    return NLPParseResult(
        command_type=command_type,
        entity_type=entity_type,
        storey_name=storey_name,
        element_id=element_id,
        attributes=attributes,
        raw_command=command,
    )


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------


def _detect_command_type(text: str) -> NLPCommandType:
    """Return the best-matching :class:`NLPCommandType` for *text*."""
    for cmd_type, keywords in _COMMAND_KEYWORDS.items():
        for kw in keywords:
            if kw in text:
                return cmd_type
    return NLPCommandType.UNKNOWN


def _detect_entity_type(text: str) -> str | None:
    """Return the IFC class name that best matches *text*, or ``None``."""
    for keyword, ifc_type in _ENTITY_KEYWORDS.items():
        if keyword in text:
            return ifc_type
    return None


def _detect_storey(text: str) -> str | None:
    """Return a ``"Story N"`` string if *text* references a building storey."""
    for ordinal, number in _ORDINALS.items():
        if ordinal in text:
            return f"Story {number}"

    # Match patterns like "story 2", "storey 3", "floor 1", "3 stories"
    match = re.search(r"\b(?:stor(?:e?y|ies?)|floor)\s*(\d+)\b", text)
    if match:
        return f"Story {match.group(1)}"

    # Match "N stor(e)y/stories" – number comes before the keyword
    match = re.search(r"\b(\d+)\s*(?:stor(?:e?y|ies?)|floor)\b", text)
    if match:
        return f"Story {match.group(1)}"

    return None


def _detect_element_id(text: str) -> int | None:
    """Return an element Express ID if *text* contains ``"id <number>"`` or ``"room <number>"``."""
    match = re.search(r"\bid\s*[:#]?\s*(\d+)\b", text)
    if match:
        return int(match.group(1))

    # e.g. "room 101"
    match = re.search(r"\broom\s+(\d+)\b", text)
    if match:
        return int(match.group(1))

    return None


def _detect_attributes(text: str) -> dict[str, Any]:
    """Extract attribute name/value pairs from *text*.

    Recognises patterns like ``"thickness to 20 cm"`` or ``"name to Lobby"``.
    """
    attrs: dict[str, Any] = {}

    # Wall thickness: "thickness to 20", "thickness of 20 cm", "thickness in the room to 20 cm"
    # Require "to" or "of" before the number to avoid matching unrelated numbers.
    match = re.search(r"\bthickness\b.{0,40}?\b(?:to|of)\s+(\d+(?:\.\d+)?)\s*(?:cm|mm|m)?", text)
    if match:
        attrs["Thickness"] = float(match.group(1))

    # Name: "name to <value>" or "rename to <value>"
    match = re.search(r"\b(?:name|rename)\s+to\s+['\"]?([A-Za-z0-9 _-]+)['\"]?", text)
    if match:
        attrs["Name"] = match.group(1).strip()

    # Height: "height to 3 m"
    match = re.search(r"\bheight\b.{0,20}?(\d+(?:\.\d+)?)\s*(?:cm|mm|m)?", text)
    if match:
        attrs["Height"] = float(match.group(1))

    # Width: "width to 5 m"
    match = re.search(r"\bwidth\b.{0,20}?(\d+(?:\.\d+)?)\s*(?:cm|mm|m)?", text)
    if match:
        attrs["Width"] = float(match.group(1))

    return attrs
