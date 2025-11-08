
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse
import uvicorn
from typing import Any, Dict, List, Optional
from pydantic import BaseModel
from pathlib import Path
import os

"""
Minimal MCP-style JSON-RPC server (HTTP transport) exposing 3 tools:
- list_dir(root_rel_path=".")
- read_file(root_rel_path)
- write_file(root_rel_path, content)

Sandboxed to ROOT_DIR (env var or ./sandbox). Prevents path traversal.
This is NOT an official MCP reference; it's a pragmatic, self-contained demo.
"""

# ---- Configuration ----
ROOT_DIR = Path(os.getenv("MCP_ROOT_DIR", Path(__file__).parent / "sandbox")).resolve()
ROOT_DIR.mkdir(parents=True, exist_ok=True)

# ---- JSON-RPC basic structures ----
class JsonRpcRequest(BaseModel):
    jsonrpc: str
    method: str
    params: Optional[Dict[str, Any]] = None
    id: Optional[Any] = None

def ok(id_, result):
    return {"jsonrpc": "2.0", "id": id_, "result": result}

def err(id_, code, message, data=None):
    e = {"code": code, "message": message}
    if data is not None:
        e["data"] = data
    return {"jsonrpc": "2.0", "id": id_, "error": e}

# ---- Helpers ----
def sandbox_path(root_rel_path: str) -> Path:
    raw = Path(root_rel_path)
    # Normalize and prevent traversal
    resolved = (ROOT_DIR / raw).resolve()
    if not str(resolved).startswith(str(ROOT_DIR)):
        raise HTTPException(status_code=403, detail="Path traversal blocked")
    return resolved

# ---- Tool implementations ----
def tool_list_dir(params: Dict[str, Any]):
    rel = params.get("root_rel_path", ".")
    p = sandbox_path(rel)
    if not p.exists() or not p.is_dir():
        return {"entries": [], "path": str(p), "note": "Not a directory or does not exist"}
    entries = []
    for child in sorted(p.iterdir()):
        entries.append({
            "name": child.name,
            "type": "dir" if child.is_dir() else "file",
            "size": child.stat().st_size if child.is_file() else None
        })
    return {"entries": entries, "path": str(p)}

def tool_read_file(params: Dict[str, Any]):
    rel = params.get("root_rel_path")
    if not rel:
        raise HTTPException(status_code=400, detail="root_rel_path is required")
    p = sandbox_path(rel)
    if not p.exists() or not p.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    # 1 MB guard
    if p.stat().st_size > 1_000_000:
        raise HTTPException(status_code=413, detail="File too large (>1MB)")
    content = p.read_text(encoding="utf-8", errors="replace")
    return {"path": str(p), "content": content}

def tool_write_file(params: Dict[str, Any]):
    rel = params.get("root_rel_path")
    content = params.get("content", "")
    if not rel:
        raise HTTPException(status_code=400, detail="root_rel_path is required")
    p = sandbox_path(rel)
    p.parent.mkdir(parents=True, exist_ok=True)
    # 1 MB guard
    if len(content.encode("utf-8")) > 1_000_000:
        raise HTTPException(status_code=413, detail="Content too large (>1MB)")
    p.write_text(content, encoding="utf-8")
    return {"path": str(p), "bytes_written": len(content.encode('utf-8'))}

# ---- Describe tools (MCP-style capability discovery) ----
def mcp_describe(_params: Optional[Dict[str, Any]] = None):
    return {
        "protocol": "mcp-demo-0.1",
        "server_name": "filesystem-mcp-demo",
        "capabilities": {
            "tools": [
                {
                    "name": "list_dir",
                    "description": "List files and directories under the sandbox root.",
                    "params_schema": {
                        "type": "object",
                        "properties": {
                            "root_rel_path": {"type": "string", "description": "Relative path from sandbox root", "default": "."}
                        }
                    }
                },
                {
                    "name": "read_file",
                    "description": "Read a UTF-8 text file under the sandbox root.",
                    "params_schema": {
                        "type": "object",
                        "properties": {
                            "root_rel_path": {"type": "string", "description": "Relative path from sandbox root"}
                        },
                        "required": ["root_rel_path"]
                    }
                },
                {
                    "name": "write_file",
                    "description": "Write a UTF-8 text file under the sandbox root (creates parents).",
                    "params_schema": {
                        "type": "object",
                        "properties": {
                            "root_rel_path": {"type": "string", "description": "Relative path from sandbox root"},
                            "content": {"type": "string", "description": "File content"}
                        },
                        "required": ["root_rel_path", "content"]
                    }
                }
            ]
        },
        "root_dir": str(ROOT_DIR)
    }

# ---- Router ----
TOOL_MAP = {
    "list_dir": tool_list_dir,
    "read_file": tool_read_file,
    "write_file": tool_write_file,
}

app = FastAPI(title="MCP Demo Server", version="0.1.0")

@app.post("/mcp")
async def mcp(request: Request):
    body = await request.json()
    try:
        req = JsonRpcRequest(**body)
    except Exception as e:
        return JSONResponse(status_code=400, content=err(None, -32600, f"Invalid Request: {e}"))

    if req.jsonrpc != "2.0":
        return JSONResponse(content=err(req.id, -32600, "Invalid JSON-RPC version"))

    try:
        if req.method == "mcp.describe":
            return ok(req.id, mcp_describe(req.params))
        elif req.method == "tool.invoke":
            if not req.params or "name" not in req.params:
                return JSONResponse(content=err(req.id, -32602, "Missing 'name' in params"))
            name = req.params["name"]
            params = req.params.get("params", {}) or {}
            tool = TOOL_MAP.get(name)
            if not tool:
                return JSONResponse(content=err(req.id, -32601, f"Unknown tool '{name}'"))
            result = tool(params)
            return ok(req.id, {"tool": name, "data": result})
        else:
            return JSONResponse(content=err(req.id, -32601, f"Method not found: {req.method}"))
    except HTTPException as he:
        return JSONResponse(content=err(req.id, he.status_code, he.detail))
    except Exception as e:
        return JSONResponse(content=err(req.id, -32000, f"Server error: {e}"))

if __name__ == "__main__":
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run("server:app", host="0.0.0.0", port=port, reload=True)
