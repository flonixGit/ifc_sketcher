"""Unit tests for the NLP parser and the MCP server dispatcher."""

from __future__ import annotations

import os
import sys
import tempfile

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from ifc_sketcher.ifc_crud import create_ifc_file
from ifc_sketcher.models import NLPCommandType
from ifc_sketcher.nlp_parser import parse_nlp_command
from ifc_sketcher.server import _dispatch


# ---------------------------------------------------------------------------
# NLP parser tests
# ---------------------------------------------------------------------------


class TestNLPParser:
    """Tests for parse_nlp_command."""

    def test_list_rooms_on_first_floor(self):
        result = parse_nlp_command("List all rooms on the first floor.")
        assert result.command_type == NLPCommandType.LIST
        assert result.entity_type == "IfcSpace"
        assert result.storey_name == "Story 1"

    def test_delete_window(self):
        result = parse_nlp_command("Delete the window in room 101.")
        assert result.command_type == NLPCommandType.DELETE
        assert result.entity_type == "IfcWindow"
        assert result.element_id == 101

    def test_update_wall_thickness(self):
        result = parse_nlp_command("Update the wall thickness in the living room to 20 cm.")
        assert result.command_type == NLPCommandType.UPDATE
        assert result.entity_type == "IfcWall"
        assert result.attributes.get("Thickness") == 20.0

    def test_generate_from_dxf(self):
        result = parse_nlp_command("Generate a new IFC file from DXF 2D data of 3 stories!")
        assert result.command_type == NLPCommandType.GENERATE
        assert result.storey_name == "Story 3"

    def test_visualize_alternative(self):
        result = parse_nlp_command("Visualize alternative #2 for the bathroom in the second story!")
        assert result.command_type == NLPCommandType.VISUALIZE
        assert result.entity_type in ("IfcSpace", "IfcSanitaryTerminal")
        assert result.storey_name == "Story 2"

    def test_create_command(self):
        result = parse_nlp_command("Add a new wall to the building.")
        assert result.command_type == NLPCommandType.CREATE
        assert result.entity_type == "IfcWall"

    def test_unknown_command(self):
        result = parse_nlp_command("foobar baz quux")
        assert result.command_type == NLPCommandType.UNKNOWN

    def test_storey_numeric(self):
        result = parse_nlp_command("Show elements on floor 2.")
        assert result.storey_name == "Story 2"

    def test_ordinal_second(self):
        result = parse_nlp_command("List doors on the second floor.")
        assert result.storey_name == "Story 2"
        assert result.entity_type == "IfcDoor"

    def test_raw_command_preserved(self):
        cmd = "Delete the window in room 101."
        result = parse_nlp_command(cmd)
        assert result.raw_command == cmd


# ---------------------------------------------------------------------------
# Server dispatcher tests
# ---------------------------------------------------------------------------


@pytest.fixture()
def ifc_file(tmp_path) -> str:
    """Create a fresh IFC file and return its path."""
    path = str(tmp_path / "server_test.ifc")
    create_ifc_file(path, num_stories=1)
    return path


class TestServerDispatch:
    def test_dispatch_create(self, tmp_path):
        path = str(tmp_path / "dispatch.ifc")
        result = _dispatch("create_ifc_file", {"file_path": path})
        assert result.success
        assert os.path.isfile(path)

    def test_dispatch_read(self, ifc_file):
        result = _dispatch("read_ifc_elements", {"file_path": ifc_file})
        assert result.success

    def test_dispatch_update(self, ifc_file):
        # Read a storey to get its ID
        read = _dispatch("read_ifc_elements", {"file_path": ifc_file, "entity_type": "IfcBuildingStorey"})
        assert read.success and read.data
        eid = read.data[0].id
        result = _dispatch(
            "update_ifc_element",
            {"file_path": ifc_file, "element_id": eid, "attributes": {"Name": "Updated"}},
        )
        assert result.success

    def test_dispatch_delete(self, ifc_file):
        read = _dispatch("read_ifc_elements", {"file_path": ifc_file, "entity_type": "IfcBuildingStorey"})
        assert read.success and read.data
        eid = read.data[0].id
        result = _dispatch("delete_ifc_element", {"file_path": ifc_file, "element_id": eid})
        assert result.success

    def test_dispatch_visualize(self, ifc_file):
        result = _dispatch("visualize_ifc", {"file_path": ifc_file})
        assert result.success
        assert "IFC File" in result.message

    def test_dispatch_nlp_list(self, ifc_file):
        result = _dispatch(
            "process_nlp_command",
            {"command": "List all rooms on the first floor.", "file_path": ifc_file},
        )
        assert result.success

    def test_dispatch_nlp_update_no_id(self, ifc_file):
        """NLP update without an element ID falls back to a read/list."""
        result = _dispatch(
            "process_nlp_command",
            {"command": "Update the wall thickness to 20 cm.", "file_path": ifc_file},
        )
        assert result.success

    def test_dispatch_nlp_delete_no_id(self, ifc_file):
        result = _dispatch(
            "process_nlp_command",
            {"command": "Delete the wall.", "file_path": ifc_file},
        )
        assert not result.success  # cannot delete without an element ID

    def test_dispatch_unknown_tool(self, ifc_file):
        result = _dispatch("nonexistent_tool", {"file_path": ifc_file})
        assert not result.success

    def test_dispatch_generate_dxf_missing(self, tmp_path):
        result = _dispatch(
            "generate_ifc_from_dxf",
            {
                "dxf_path": str(tmp_path / "missing.dxf"),
                "ifc_output_path": str(tmp_path / "out.ifc"),
            },
        )
        assert not result.success
