# ifc_sketcher

A minimal, functional **MCP (Model Context Protocol) server** in Python that provides CRUD operations for **IFC (Industry Foundation Classes)** files.  The server is designed to be integrated with multi-agent frameworks such as GitHub Copilot and processes natural-language (NLP) inputs to generate, modify, or visualise IFC-based architectural data (floor plans, rooms, stories, etc.).

---

## Features

| Capability | Details |
|---|---|
| **Create** | Initialise new IFC project files with configurable stories |
| **Read** | Query/filter IFC elements by type or storey |
| **Update** | Modify element attributes (name, thickness, height, …) |
| **Delete** | Remove elements by Express ID |
| **Generate** | Bootstrap an IFC model from 2-D DXF data |
| **Visualise** | ASCII textual summary of a storey or element |
| **NLP** | Interpret natural-language commands and dispatch the right operation |

---

## Project Structure

```
ifc_sketcher/
├── pyproject.toml                  # Project metadata & dependencies
├── src/
│   └── ifc_sketcher/
│       ├── __init__.py
│       ├── models.py               # Pydantic request / response models
│       ├── ifc_crud.py             # Core CRUD operations (IfcOpenShell)
│       ├── nlp_parser.py           # Keyword-based NLP command parser
│       └── server.py               # MCP server (tool registration & dispatch)
└── tests/
    ├── test_ifc_crud.py            # Unit tests for CRUD operations
    └── test_server.py              # Unit tests for NLP parser & dispatcher
```

---

## Requirements

- Python 3.11+
- [IfcOpenShell](https://ifcopenshell.org/) – IFC file read/write
- [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) – MCP transport
- [FastAPI](https://fastapi.tiangolo.com/) + [Uvicorn](https://www.uvicorn.org/) – optional REST interface
- [Pydantic v2](https://docs.pydantic.dev/) – data validation

---

## Setup

```bash
# 1. Clone the repository
git clone https://github.com/flonixGit/ifc_sketcher.git
cd ifc_sketcher

# 2. Create and activate a virtual environment (Python 3.11+)
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# 3. Install the package with development extras
pip install -e ".[dev]"
```

> **Note:** `ifcopenshell`, `mcp`, `fastapi`, `uvicorn`, and `pydantic` are installed automatically as declared in `pyproject.toml`.

---

## Running the MCP Server

The server communicates over **stdio** (standard MCP transport), making it easy to integrate with any MCP-compatible host (e.g., GitHub Copilot agent, Claude Desktop).

```bash
ifc-sketcher          # installed entry-point
# or directly:
python -m ifc_sketcher.server
```

### MCP Configuration Example (GitHub Copilot / Claude Desktop)

Add the following to your MCP host configuration (e.g., `.mcp.json`):

```json
{
  "mcpServers": {
    "ifc-sketcher": {
      "command": "ifc-sketcher"
    }
  }
}
```

---

## Available MCP Tools

| Tool | Description |
|---|---|
| `create_ifc_file` | Create a new IFC project file with optional stories |
| `read_ifc_elements` | Read / filter elements from an IFC file |
| `update_ifc_element` | Update element attributes by Express ID |
| `delete_ifc_element` | Delete an element by Express ID |
| `generate_ifc_from_dxf` | Generate an IFC model from a DXF source file |
| `visualize_ifc` | Textual visualisation of a storey or element |
| `process_nlp_command` | Parse and execute a natural-language command |

---

## Example NLP Prompts

These natural-language strings can be passed to the `process_nlp_command` tool:

```
"Generate a new IFC file from DXF 2D data of 3 stories!"
"Generate an alternative for the bath with 2 sinks and one mirror!"
"Visualize alternative #2 for the bathroom in the second story!"
"Update the wall thickness in the living room to 20 cm."
"List all rooms on the first floor."
"Delete the window in room 101."
```

### Example tool call (JSON)

```json
{
  "tool": "process_nlp_command",
  "arguments": {
    "command": "List all rooms on the first floor.",
    "file_path": "/path/to/building.ifc"
  }
}
```

---

## Running Tests

```bash
pytest tests/ -v
```

All 41 unit tests cover:
- IFC file creation, reading, updating, and deleting
- DXF-based IFC generation
- Element visualisation
- NLP command parsing for all supported intent types
- MCP server tool dispatch

---

## Extending

- **DXF geometry extraction**: Install [`ezdxf`](https://ezdxf.readthedocs.io/) and extend `ifc_crud.generate_from_dxf` to read polylines and create real IFC wall geometry.
- **Additional NLP entities**: Add entries to `_ENTITY_KEYWORDS` and `_COMMAND_KEYWORDS` in `nlp_parser.py`.
- **REST API**: Mount `server.py` behind a FastAPI app and expose the `_dispatch` function as HTTP endpoints for browser-based testing.
