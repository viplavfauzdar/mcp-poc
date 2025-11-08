
import json, requests, os

MCP_URL = os.getenv("MCP_URL", "http://localhost:8000/mcp")

def rpc(method, params=None, id_=1):
    payload = {"jsonrpc": "2.0", "method": method, "params": params or {}, "id": id_}
    r = requests.post(MCP_URL, json=payload, timeout=10)
    r.raise_for_status()
    return r.json()

if __name__ == "__main__":
    # 1) Discover tools
    print(json.dumps(rpc("mcp.describe"), indent=2))

    # 2) Write a file
    print(json.dumps(rpc("tool.invoke", {
        "name": "write_file",
        "params": {"root_rel_path": "notes/hello.txt", "content": "Hello from MCP demo!"}
    }), indent=2))

    # 3) List directory
    print(json.dumps(rpc("tool.invoke", {
        "name": "list_dir",
        "params": {"root_rel_path": "notes"}
    }), indent=2))

    # 4) Read file
    print(json.dumps(rpc("tool.invoke", {
        "name": "read_file",
        "params": {"root_rel_path": "notes/hello.txt"}
    }), indent=2))
