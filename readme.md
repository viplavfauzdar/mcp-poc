# MCP Proof of Concept

This workspace contains a lightweight Model Context Protocol demo with:

- `mcp-server`: A minimal JSON-RPC HTTP server exposing filesystem tools (`list_dir`, `read_file`, `write_file`) confined to a sandbox directory.
- `mcp-ui`: A Streamlit front-end that speaks to the server, browse/edit sandbox files, and optionally run Ollama-powered helpers.

The goal is to show how an MCP-capable backend and UI can work together while keeping setup friction low.

## Repository layout

| Path | Description |
| --- | --- |
| `mcp-server/` | FastAPI server plus sample sandbox content under `mcp-server/sandbox`. |
| `mcp-ui/` | Streamlit client for browsing and invoking MCP tools, with an optional Ollama agent. |
| `readme.md` | This document. |

## Quickstart

### 1. Run the MCP server

```bash
cd mcp-server
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export MCP_ROOT_DIR="$(pwd)/sandbox"   # optional
python server.py
```

The server listens on `http://localhost:8000/mcp` and automatically exposes the sandbox under `mcp-server/sandbox`.

### 2. Launch the Streamlit UI

```bash
cd ../mcp-ui
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Open the reported URL (default `http://localhost:8501`). In the sidebar, confirm the MCP endpoint matches the server (`http://localhost:8000/mcp`). If you have [Ollama](https://ollama.ai) running locally, you can also test LLM helpers and the basic agent loop; otherwise, leave those sections unused.

## Development tips

- The server sandbox contents (except `notes/`) are git-ignored; feel free to create files under `mcp-server/sandbox` without polluting commits.
- To add new tools, define a Python function in `server.py`, register it in `TOOL_MAP`, and describe it in `mcp_describe()`.
- For UI tweaks, Streamlit hot-reloads on save, so keep `streamlit run app.py` active while editing `mcp-ui/app.py`.

## Related docs

- `mcp-server/README.md` – deeper dive into the server and its API.
- `mcp-ui/README.md` – screenshots/features plus configuration knobs for the UI.
