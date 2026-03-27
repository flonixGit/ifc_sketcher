"""Unit tests for IFC CRUD operations (ifc_crud.py)."""

from __future__ import annotations

import os
import tempfile

import pytest

# Ensure the package is importable when running pytest from the repo root
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from ifc_sketcher.ifc_crud import (
    create_ifc_file,
    delete_ifc_element,
    generate_from_dxf,
    read_ifc_elements,
    update_ifc_element,
    visualize_element,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def ifc_path(tmp_path) -> str:
    """Return the path to a freshly created single-storey IFC file."""
    path = str(tmp_path / "test.ifc")
    result = create_ifc_file(path, project_name="Test Project", num_stories=2)
    assert result.success, result.message
    return path


# ---------------------------------------------------------------------------
# create_ifc_file
# ---------------------------------------------------------------------------


class TestCreateIFCFile:
    def test_creates_file(self, tmp_path):
        path = str(tmp_path / "new.ifc")
        result = create_ifc_file(path)
        assert result.success
        assert os.path.isfile(path)

    def test_creates_with_multiple_stories(self, tmp_path):
        path = str(tmp_path / "multi.ifc")
        result = create_ifc_file(path, num_stories=3)
        assert result.success
        assert "3 story" in result.message

    def test_invalid_path_fails(self):
        result = create_ifc_file("/nonexistent_dir/does/not/exist/test.ifc")
        assert not result.success


# ---------------------------------------------------------------------------
# read_ifc_elements
# ---------------------------------------------------------------------------


class TestReadIFCElements:
    def test_read_all_products(self, ifc_path):
        result = read_ifc_elements(ifc_path)
        assert result.success
        assert isinstance(result.data, list)
        assert len(result.data) > 0

    def test_filter_by_entity_type(self, ifc_path):
        result = read_ifc_elements(ifc_path, entity_type="IfcBuildingStorey")
        assert result.success
        assert all(e.type == "IfcBuildingStorey" for e in result.data)
        assert len(result.data) == 2  # we created 2 stories

    def test_filter_by_storey_name(self, ifc_path):
        result = read_ifc_elements(ifc_path, storey_name="Story 1")
        assert result.success
        # The result may be empty (no elements directly in storey), but must succeed
        assert isinstance(result.data, list)

    def test_missing_file(self, tmp_path):
        result = read_ifc_elements(str(tmp_path / "missing.ifc"))
        assert not result.success

    def test_filter_entity_type_not_present(self, ifc_path):
        result = read_ifc_elements(ifc_path, entity_type="IfcWindow")
        assert result.success
        assert result.data == []


# ---------------------------------------------------------------------------
# update_ifc_element
# ---------------------------------------------------------------------------


class TestUpdateIFCElement:
    def test_update_storey_name(self, ifc_path):
        # Find a storey to update
        read_result = read_ifc_elements(ifc_path, entity_type="IfcBuildingStorey")
        assert read_result.success and read_result.data
        storey = read_result.data[0]
        new_name = "Ground Floor"

        update_result = update_ifc_element(ifc_path, storey.id, {"Name": new_name})
        assert update_result.success, update_result.message

        # Verify persistence
        verify = read_ifc_elements(ifc_path, entity_type="IfcBuildingStorey")
        names = [e.attributes.get("Name") for e in verify.data]
        assert new_name in names

    def test_update_missing_element(self, ifc_path):
        result = update_ifc_element(ifc_path, element_id=999999, attributes={"Name": "X"})
        assert not result.success

    def test_update_missing_file(self, tmp_path):
        result = update_ifc_element(str(tmp_path / "missing.ifc"), element_id=1, attributes={"Name": "X"})
        assert not result.success


# ---------------------------------------------------------------------------
# delete_ifc_element
# ---------------------------------------------------------------------------


class TestDeleteIFCElement:
    def test_delete_storey(self, ifc_path):
        read_result = read_ifc_elements(ifc_path, entity_type="IfcBuildingStorey")
        assert read_result.success and read_result.data
        storey_id = read_result.data[-1].id  # Delete the last storey

        delete_result = delete_ifc_element(ifc_path, storey_id)
        assert delete_result.success, delete_result.message

        # Verify the storey is gone
        after = read_ifc_elements(ifc_path, entity_type="IfcBuildingStorey")
        ids_after = [e.id for e in after.data]
        assert storey_id not in ids_after

    def test_delete_missing_element(self, ifc_path):
        result = delete_ifc_element(ifc_path, element_id=999999)
        assert not result.success

    def test_delete_missing_file(self, tmp_path):
        result = delete_ifc_element(str(tmp_path / "missing.ifc"), element_id=1)
        assert not result.success


# ---------------------------------------------------------------------------
# generate_from_dxf
# ---------------------------------------------------------------------------


class TestGenerateFromDXF:
    def test_generate_missing_dxf(self, tmp_path):
        result = generate_from_dxf(
            str(tmp_path / "missing.dxf"),
            str(tmp_path / "out.ifc"),
        )
        assert not result.success

    def test_generate_with_stub_dxf(self, tmp_path):
        """Generate IFC from a minimal (stub) DXF file."""
        dxf_path = str(tmp_path / "minimal.dxf")
        # Write a minimal valid DXF content (R12 format)
        with open(dxf_path, "w") as fh:
            fh.write("  0\nSECTION\n  2\nHEADER\n  0\nENDSEC\n  0\nEOF\n")
        ifc_out = str(tmp_path / "out.ifc")
        result = generate_from_dxf(dxf_path, ifc_out, num_stories=3)
        assert result.success
        assert os.path.isfile(ifc_out)
        assert "3 story" in result.message


# ---------------------------------------------------------------------------
# visualize_element
# ---------------------------------------------------------------------------


class TestVisualizeElement:
    def test_visualize_full_file(self, ifc_path):
        result = visualize_element(ifc_path)
        assert result.success
        assert "IFC File" in result.message

    def test_visualize_storey(self, ifc_path):
        result = visualize_element(ifc_path, storey_name="Story 1")
        assert result.success
        assert "Story 1" in result.message

    def test_visualize_missing_storey(self, ifc_path):
        result = visualize_element(ifc_path, storey_name="Nonexistent")
        assert not result.success

    def test_visualize_element_by_id(self, ifc_path):
        read_result = read_ifc_elements(ifc_path, entity_type="IfcBuildingStorey")
        assert read_result.data
        eid = read_result.data[0].id
        result = visualize_element(ifc_path, element_id=eid)
        assert result.success
        assert str(eid) in result.message

    def test_visualize_missing_file(self, tmp_path):
        result = visualize_element(str(tmp_path / "missing.ifc"))
        assert not result.success
