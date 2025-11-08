
# MCP Demo UI (Streamlit)

Visual client for the **Minimal MCP-style Server**. Explore the sandbox filesystem, edit files, send ad-hoc JSON-RPC requests, and experiment with Ollama-powered helpers in one Streamlit app.

## Features
- Directory browser with breadcrumbs, quick actions, and inline file reads/writes
- Live capabilities panel (`mcp.describe`) that surfaces the server `root_dir`
- Raw JSON playground for any JSON-RPC call
- LLM Quick Test that can summarize or analyze the current MCP setup via Ollama
- Lightweight agent loop that lets an Ollama model plan tool invocations step-by-step

## Prerequisites
- Python 3.10+ plus `pip`
- Running MCP server (e.g., [`mcp-minimal`](../mcp-minimal)) listening on `http://localhost:8000/mcp`
- Optional: [Ollama](https://ollama.ai) with at least one local model (defaults to `http://localhost:11434`)

## Setup
```bash
cd mcp-ui
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Run
Start or confirm the MCP server is active (from the `mcp-minimal` repo):

```bash
python server.py
```

Then launch the UI:

```bash
cd mcp-ui
source .venv/bin/activate
streamlit run app.py
```

Open the Streamlit URL (usually http://localhost:8501). The UI is organized as:

- **Sidebar** – Configure MCP endpoint (`MCP_URL`), sandbox relative path, and Ollama settings. Shows `mcp.describe`.
- **Directory panel** – Browse folders, drill in via breadcrumbs, list directories, and trigger read/write actions.
- **Editor panel** – Edit any relative path; default pre-fills the last file you read.
- **Raw JSON playground** – Send arbitrary JSON-RPC payloads and see structured responses.
- **LLM Quick Test** – Single-shot prompt to Ollama; optionally injects current MCP capabilities as system context.
- **Agent** – Simple ReAct-style harness where the model emits JSON actions that are executed via MCP tools until `final`.

## Configuration
Environment variables override the defaults before Streamlit loads:

| Variable | Purpose | Default |
| --- | --- | --- |
| `MCP_URL` | Base endpoint passed to every JSON-RPC call | `http://localhost:8000/mcp` |
| `OLLAMA_BASE_URL` | Host for `/api/tags`, `/api/generate`, `/api/chat` | `http://localhost:11434` |

Inside the UI you can further tweak:
- **Sandbox relative path** – Starting folder for the directory browser (`.` by default)
- **Ollama model** – Auto-populated from `/api/tags`; pick any installed model
- **Agent max steps** – Limit how many tool/action iterations the model can emit

## Troubleshooting
- *Cannot connect to MCP endpoint* – Ensure `server.py` is running and accessible from the UI machine; update the sidebar URL if ports differ.
- *Ollama sections fail* – Start the Ollama daemon (`ollama serve`) and verify `/api/tags` responds; or disable those features by leaving defaults and ignoring the sections.
- *Permission errors when writing files* – Confirm the MCP server allows writes in the selected sandbox path.
