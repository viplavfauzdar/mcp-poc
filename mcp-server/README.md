
# Minimal MCP-style Server (Filesystem Demo)

> A pragmatic, self-contained demo of an **MCP-style** JSON-RPC server over HTTP.  
> Exposes 3 tools: `list_dir`, `read_file`, `write_file`, all sandboxed to `ROOT_DIR`.

## Why this project?
- Mimics the **Model Context Protocol** pattern: client discovers capabilities via `mcp.describe`, then invokes tools via `tool.invoke`.
- Safe-by-default: path traversal blocked, 1 MB guards, sandboxed root.
- Easy to extend: add Python functions to `TOOL_MAP`.

> ⚠️ This is a **demo**, not the official OpenAI MCP server implementation.

---

## Quickstart

```bash
# 1) Create & activate a venv
python3 -m venv .venv
source .venv/bin/activate

# 2) Install deps
pip install -r requirements.txt

# 3) (Optional) Set sandbox root
export MCP_ROOT_DIR="$(pwd)/sandbox"

# 4) Run server (port 8000)
python server.py
```

In another terminal:

```bash
# Discover tools
curl -s localhost:8000/mcp -H 'Content-Type: application/json' -d '{
  "jsonrpc":"2.0",
  "method":"mcp.describe",
  "id":1
}' | jq

# Write a file
curl -s localhost:8000/mcp -H 'Content-Type: application/json' -d '{
  "jsonrpc":"2.0",
  "method":"tool.invoke",
  "params":{"name":"write_file","params":{"root_rel_path":"notes/hello.txt","content":"Hello from MCP demo!"}},
  "id":2
}' | jq

# List dir
curl -s localhost:8000/mcp -H 'Content-Type: application/json' -d '{
  "jsonrpc":"2.0",
  "method":"tool.invoke",
  "params":{"name":"list_dir","params":{"root_rel_path":"notes"}},
  "id":3
}' | jq

# Read file
curl -s localhost:8000/mcp -H 'Content-Type: application/json' -d '{
  "jsonrpc":"2.0",
  "method":"tool.invoke",
  "params":{"name":"read_file","params":{"root_rel_path":"notes/hello.txt"}},
  "id":4
}' | jq
```

Or use the Python client:

```bash
python client_demo.py
```

---

## Extending with Your Own Tools

1. Add a Python function that accepts a `Dict[str, Any]` (params) and returns JSON-serializable data.
2. Register it in `TOOL_MAP`.
3. Add a descriptor entry in `mcp_describe()` so clients know the schema.

Example:

```python
def tool_tail(params):
    rel = params.get("root_rel_path")
    n = int(params.get("lines", 50))
    p = sandbox_path(rel)
    if not p.exists() or not p.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    with p.open("rb") as f:
        data = f.read()
    tail = b"\n".join(data.splitlines()[-n:]).decode("utf-8", "replace")
    return {"path": str(p), "lines": n, "tail": tail}
```

Then register:
```python
TOOL_MAP["tail"] = tool_tail
```

And document in `mcp_describe()`.

---

## Using with Local LLMs (Ollama, LangChain)

You can wrap each tool as a **LangChain Tool** that calls this HTTP JSON-RPC server. Example snippet:

```python
from langchain.tools import BaseTool
import requests, json

class McpTool(BaseTool):
    name: str
    description: str

    def _run(self, *args, **kwargs):
        params = kwargs if kwargs else {}
        payload = {
            "jsonrpc": "2.0",
            "method": "tool.invoke",
            "params": {"name": self.name, "params": params},
            "id": 1
        }
        r = requests.post("http://localhost:8000/mcp", json=payload, timeout=10)
        r.raise_for_status()
        return r.json()

    async def _arun(self, *args, **kwargs):
        raise NotImplementedError
```

Instantiate tools:

```python
list_dir_tool = McpTool(name="list_dir", description="List directory contents under sandbox")
read_file_tool = McpTool(name="read_file", description="Read a UTF-8 text file")
write_file_tool = McpTool(name="write_file", description="Write a UTF-8 text file")
```

Then pass them to an agent that uses **Ollama** as the LLM.

---

## Security Notes
- All paths are forced under `ROOT_DIR`; traversal is blocked.
- 1 MB size guards on read/write to avoid abuse.
- Add auth (e.g., bearer token) behind a reverse proxy if exposing beyond localhost.

---

## License
MIT
