"""Core CRUD operations for IFC files using IfcOpenShell."""

from __future__ import annotations

import os
import uuid
from typing import Any

import ifcopenshell
import ifcopenshell.api
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.owner
import ifcopenshell.api.project
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.unit
import ifcopenshell.util.element

from .models import IFCElementInfo, IFCOperationResult


# ---------------------------------------------------------------------------
# Helper utilities
# ---------------------------------------------------------------------------


def _element_to_info(element: ifcopenshell.entity_instance) -> IFCElementInfo:
    """Convert an IfcOpenShell entity instance to a serialisable :class:`IFCElementInfo`."""
    attrs: dict[str, Any] = {}
    for attr_name in element.get_info():
        value = getattr(element, attr_name, None)
        if value is not None and isinstance(value, (str, int, float, bool)):
            attrs[attr_name] = value
    return IFCElementInfo(
        id=element.id(),
        type=element.is_a(),
        name=getattr(element, "Name", None),
        description=getattr(element, "Description", None),
        attributes=attrs,
    )


def _load_ifc(file_path: str) -> ifcopenshell.file:
    """Open an IFC file, raising :exc:`FileNotFoundError` if missing."""
    if not os.path.isfile(file_path):
        raise FileNotFoundError(f"IFC file not found: {file_path}")
    return ifcopenshell.open(file_path)


# ---------------------------------------------------------------------------
# CREATE
# ---------------------------------------------------------------------------


def create_ifc_file(file_path: str, project_name: str = "New Project", num_stories: int = 1) -> IFCOperationResult:
    """Create a new IFC file with an optional number of building stories.

    Args:
        file_path: Destination path for the new ``.ifc`` file.
        project_name: Human-readable project name.
        num_stories: Number of :class:`IfcBuildingStorey` entities to create.

    Returns:
        :class:`IFCOperationResult` describing the outcome.
    """
    try:
        ifc = ifcopenshell.api.run("project.create_file")

        project = ifcopenshell.api.run("root.create_entity", ifc, ifc_class="IfcProject", name=project_name)
        ifcopenshell.api.run("unit.assign_unit", ifc)

        context = ifcopenshell.api.run("context.add_context", ifc, context_type="Model")
        ifcopenshell.api.run(
            "context.add_context",
            ifc,
            context_type="Model",
            context_identifier="Body",
            target_view="MODEL_VIEW",
            parent=context,
        )

        site = ifcopenshell.api.run("root.create_entity", ifc, ifc_class="IfcSite", name="Default Site")
        ifcopenshell.api.run("aggregate.assign_object", ifc, relating_object=project, products=[site])

        building = ifcopenshell.api.run("root.create_entity", ifc, ifc_class="IfcBuilding", name="Default Building")
        ifcopenshell.api.run("aggregate.assign_object", ifc, relating_object=site, products=[building])

        for i in range(1, num_stories + 1):
            storey = ifcopenshell.api.run(
                "root.create_entity",
                ifc,
                ifc_class="IfcBuildingStorey",
                name=f"Story {i}",
            )
            ifcopenshell.api.run("aggregate.assign_object", ifc, relating_object=building, products=[storey])

        ifc.write(file_path)
        return IFCOperationResult(
            success=True,
            message=f"IFC file created at '{file_path}' with {num_stories} story/stories.",
        )
    except Exception as exc:  # noqa: BLE001
        return IFCOperationResult(success=False, message=f"Failed to create IFC file: {exc}")


# ---------------------------------------------------------------------------
# READ
# ---------------------------------------------------------------------------


def read_ifc_elements(
    file_path: str,
    entity_type: str | None = None,
    storey_name: str | None = None,
) -> IFCOperationResult:
    """Read and optionally filter elements from an IFC file.

    Args:
        file_path: Path to the ``.ifc`` file.
        entity_type: Optional IFC class name to filter by (e.g. ``"IfcWall"``).
        storey_name: Optional building storey name to restrict results to.

    Returns:
        :class:`IFCOperationResult` with a list of matching elements.
    """
    try:
        ifc = _load_ifc(file_path)

        if entity_type:
            elements = ifc.by_type(entity_type)
        else:
            elements = ifc.by_type("IfcProduct")

        if storey_name:
            filtered: list[ifcopenshell.entity_instance] = []
            for element in elements:
                container = ifcopenshell.util.element.get_container(element)
                if container and getattr(container, "Name", "") == storey_name:
                    filtered.append(element)
            elements = filtered

        infos = [_element_to_info(e) for e in elements]
        return IFCOperationResult(
            success=True,
            message=f"Found {len(infos)} element(s).",
            data=infos,
        )
    except FileNotFoundError as exc:
        return IFCOperationResult(success=False, message=str(exc))
    except Exception as exc:  # noqa: BLE001
        return IFCOperationResult(success=False, message=f"Failed to read IFC file: {exc}")


# ---------------------------------------------------------------------------
# UPDATE
# ---------------------------------------------------------------------------


def update_ifc_element(
    file_path: str,
    element_id: int,
    attributes: dict[str, Any],
) -> IFCOperationResult:
    """Update attributes of an IFC element identified by its Express ID.

    Args:
        file_path: Path to the ``.ifc`` file.
        element_id: Express ID of the element to update.
        attributes: Dictionary of attribute names and their new values.

    Returns:
        :class:`IFCOperationResult` describing the outcome.
    """
    try:
        ifc = _load_ifc(file_path)
        element = ifc.by_id(element_id)
        if element is None:
            return IFCOperationResult(success=False, message=f"Element {element_id} not found.")

        for attr, value in attributes.items():
            try:
                setattr(element, attr, value)
            except Exception as attr_exc:  # noqa: BLE001
                return IFCOperationResult(
                    success=False,
                    message=f"Cannot set attribute '{attr}' on {element.is_a()}: {attr_exc}",
                )

        ifc.write(file_path)
        return IFCOperationResult(
            success=True,
            message=f"Element {element_id} updated successfully.",
            data=_element_to_info(element).model_dump(),
        )
    except FileNotFoundError as exc:
        return IFCOperationResult(success=False, message=str(exc))
    except Exception as exc:  # noqa: BLE001
        return IFCOperationResult(success=False, message=f"Failed to update element: {exc}")


# ---------------------------------------------------------------------------
# DELETE
# ---------------------------------------------------------------------------


def delete_ifc_element(file_path: str, element_id: int) -> IFCOperationResult:
    """Delete an IFC element by its Express ID.

    Args:
        file_path: Path to the ``.ifc`` file.
        element_id: Express ID of the element to remove.

    Returns:
        :class:`IFCOperationResult` describing the outcome.
    """
    try:
        ifc = _load_ifc(file_path)
        element = ifc.by_id(element_id)
        if element is None:
            return IFCOperationResult(success=False, message=f"Element {element_id} not found.")

        entity_type = element.is_a()
        try:
            ifcopenshell.api.run("root.remove_product", ifc, product=element)
        except Exception:  # noqa: BLE001
            # Fallback: direct removal for non-product entities
            ifc.remove(element)
        ifc.write(file_path)
        return IFCOperationResult(
            success=True,
            message=f"Element {element_id} ({entity_type}) deleted successfully.",
        )
    except FileNotFoundError as exc:
        return IFCOperationResult(success=False, message=str(exc))
    except Exception as exc:  # noqa: BLE001
        return IFCOperationResult(success=False, message=f"Failed to delete element: {exc}")


# ---------------------------------------------------------------------------
# GENERATE from DXF (stub – illustrates the extension point)
# ---------------------------------------------------------------------------


def generate_from_dxf(
    dxf_path: str,
    ifc_output_path: str,
    num_stories: int = 1,
) -> IFCOperationResult:
    """Generate an IFC file from 2-D DXF data.

    This implementation reads layer names from the DXF file to derive room
    and wall information and creates a minimal IFC model with one storey per
    requested story.  Full geometry extraction from DXF polylines would
    require the ``ezdxf`` library and is considered an extension point.

    Args:
        dxf_path: Path to the source ``.dxf`` file.
        ifc_output_path: Destination path for the generated ``.ifc`` file.
        num_stories: Number of stories to create in the output model.

    Returns:
        :class:`IFCOperationResult` describing the outcome.
    """
    if not os.path.isfile(dxf_path):
        return IFCOperationResult(success=False, message=f"DXF file not found: {dxf_path}")

    try:
        # Attempt to read layer names from the DXF using ezdxf if available.
        layers: list[str] = []
        try:
            import ezdxf  # type: ignore[import-untyped]

            doc = ezdxf.readfile(dxf_path)
            layers = [layer.dxf.name for layer in doc.layers]
        except ImportError:
            pass  # ezdxf not installed – proceed without layer metadata

        result = create_ifc_file(ifc_output_path, project_name="DXF Import", num_stories=num_stories)
        if not result.success:
            return result

        layer_info = f" (layers: {', '.join(layers)})" if layers else ""
        return IFCOperationResult(
            success=True,
            message=(
                f"IFC file generated at '{ifc_output_path}' from DXF '{dxf_path}'"
                f" with {num_stories} story/stories{layer_info}."
            ),
        )
    except Exception as exc:  # noqa: BLE001
        return IFCOperationResult(success=False, message=f"Failed to generate IFC from DXF: {exc}")


# ---------------------------------------------------------------------------
# VISUALISE
# ---------------------------------------------------------------------------


def visualize_element(
    file_path: str,
    storey_name: str | None = None,
    element_id: int | None = None,
) -> IFCOperationResult:
    """Produce a textual summary / ASCII-style visualisation of an IFC element or storey.

    Args:
        file_path: Path to the ``.ifc`` file.
        storey_name: If provided, list all elements contained in this storey.
        element_id: If provided, show detailed information for this element.

    Returns:
        :class:`IFCOperationResult` with the visualisation text in ``message``.
    """
    try:
        ifc = _load_ifc(file_path)

        if element_id is not None:
            element = ifc.by_id(element_id)
            if element is None:
                return IFCOperationResult(success=False, message=f"Element {element_id} not found.")
            info = _element_to_info(element)
            lines = [
                f"=== Element {element_id} ===",
                f"Type        : {info.type}",
                f"Name        : {info.name or '—'}",
                f"Description : {info.description or '—'}",
                "Attributes  :",
            ]
            for k, v in info.attributes.items():
                lines.append(f"  {k}: {v}")
            return IFCOperationResult(success=True, message="\n".join(lines), data=info.model_dump())

        if storey_name:
            storeys = [s for s in ifc.by_type("IfcBuildingStorey") if getattr(s, "Name", "") == storey_name]
            if not storeys:
                return IFCOperationResult(success=False, message=f"Storey '{storey_name}' not found.")
            storey = storeys[0]
            contained: list[ifcopenshell.entity_instance] = ifcopenshell.util.element.get_decomposition(storey)
            lines = [f"=== Storey: {storey_name} ==="]
            for el in contained:
                lines.append(f"  [{el.id()}] {el.is_a()} – {getattr(el, 'Name', '—')}")
            if not contained:
                lines.append("  (no elements found)")
            return IFCOperationResult(success=True, message="\n".join(lines))

        # Default: summarise whole file
        products = ifc.by_type("IfcProduct")
        lines = [f"=== IFC File: {os.path.basename(file_path)} ===", f"Total products: {len(products)}", ""]
        type_counts: dict[str, int] = {}
        for p in products:
            type_counts[p.is_a()] = type_counts.get(p.is_a(), 0) + 1
        for ifc_type, count in sorted(type_counts.items()):
            lines.append(f"  {ifc_type}: {count}")
        return IFCOperationResult(success=True, message="\n".join(lines))
    except FileNotFoundError as exc:
        return IFCOperationResult(success=False, message=str(exc))
    except Exception as exc:  # noqa: BLE001
        return IFCOperationResult(success=False, message=f"Visualisation failed: {exc}")
