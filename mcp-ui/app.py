import os
import json
import requests
import streamlit as st
from typing import Optional, Dict, Any, List

st.set_page_config(page_title="MCP Demo UI", layout="wide")

st.title("🧰 MCP Demo UI")
st.caption("Visual client for the minimal MCP-style server (list/read/write files in a sandbox).")

default_url = os.getenv("MCP_URL", "http://localhost:8000/mcp")
mcp_url = st.sidebar.text_input("MCP Endpoint", value=default_url, help="HTTP JSON-RPC endpoint for MCP")
sandbox_hint = st.sidebar.text_input("Sandbox relative path", value=".", help="Start folder to explore (relative to server's ROOT_DIR)")

# --- Ollama settings ---
ollama_base = st.sidebar.text_input(
    "Ollama Base URL",
    value=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
    help="Default local endpoint"
)
try:
    models_resp = requests.get(f"{ollama_base.rstrip('/')}/api/tags", timeout=5)
    models = [m.get("name") for m in models_resp.json().get("models", [])]
except Exception:
    models = ["llama3.1"]

ollama_model = st.sidebar.selectbox(
    "Ollama Model (detected)",
    options=models,
    index=0 if models else None,
    help="Automatically detected running models from Ollama"
)

def rpc(method: str, params: Optional[dict] = None, id_: int = 1) -> dict:
    payload = {"jsonrpc": "2.0", "method": method, "params": params or {}, "id": id_}
    r = requests.post(mcp_url, json=payload, timeout=20)
    r.raise_for_status()
    return r.json()

# --- Ollama helpers ---
def ollama_generate(prompt: str, model: str, base: str, system: str = None, options: dict = None) -> str:
    """Call Ollama /api/generate (no streaming). Optionally include a system preface and sampling options."""
    url = f"{base.rstrip('/')}/api/generate"
    full_prompt = (system + "\n\n" + prompt) if system else prompt
    payload = {"model": model, "prompt": full_prompt, "stream": False}
    if options:
        payload["options"] = options
    r = requests.post(url, json=payload, timeout=60)
    r.raise_for_status()
    data = r.json()
    return data.get("response", "")


def get_tools_for_prompt() -> str:
    """Build a compact text catalog of MCP tools for the agent prompt."""
    try:
        desc = rpc("mcp.describe", id_=101)
        tools = (desc.get("result", {}) or {}).get("capabilities", {}).get("tools", [])
        lines = []
        for t in tools:
            name = t.get("name")
            d = t.get("description", "")
            schema = t.get("params_schema", {})
            lines.append(f"- {name}: {d} | schema: {json.dumps(schema)}")
        return "\n".join(lines) if lines else "(no tools)"
    except Exception as e:
        return f"(failed to fetch tools: {e})"

# --- Ollama chat (streaming) helper ---
def ollama_chat_stream(messages: List[Dict[str, str]], base: str, model: str, options: dict = None):
    """Yield assistant text chunks from /api/chat streaming responses."""
    url = f"{base.rstrip('/')}/api/chat"
    payload = {"model": model, "messages": messages, "stream": True}
    if options:
        payload["options"] = options
    with requests.post(url, json=payload, stream=True, timeout=300) as r:
        r.raise_for_status()
        for line in r.iter_lines(decode_unicode=True):
            if not line:
                continue
            try:
                obj = json.loads(line)
            except Exception:
                continue
            # Ollama may send either 'message': {content: ...} or 'delta': {content: ...}
            if isinstance(obj, dict):
                if "message" in obj and obj["message"] and isinstance(obj["message"], dict):
                    chunk = obj["message"].get("content", "")
                    if chunk:
                        yield chunk
                elif "delta" in obj and obj["delta"] and isinstance(obj["delta"], dict):
                    chunk = obj["delta"].get("content", "")
                    if chunk:
                        yield chunk
                # stop on done flag
                if obj.get("done"):
                    break

with st.sidebar:
    st.subheader("Capabilities")
    try:
        desc = rpc("mcp.describe", id_=100)
        st.code(json.dumps(desc.get("result", {}), indent=2), language="json")
        root_dir = desc.get("result", {}).get("root_dir")
        if root_dir:
            st.info(f"Server ROOT_DIR: {root_dir}")
    except Exception as e:
        st.error(f"Describe failed: {e}")

col_left, col_right = st.columns([1, 1.2], gap="large")

with col_left:
    st.subheader("📂 Directory")
    path = st.text_input("Relative path", value=sandbox_hint, key="path_input")
    if st.button("List Directory"):
        try:
            res = rpc("tool.invoke", {"name": "list_dir", "params": {"root_rel_path": path}}, id_=2)
            data = (res.get("result") or {}).get("data") or {}
            st.session_state["entries"] = data.get("entries", [])
            st.session_state["current_path"] = path
        except Exception as e:
            st.error(f"List failed: {e}")

    entries = st.session_state.get("entries", [])
    cur = st.session_state.get("current_path", path)
    st.write(f"**Current:** `{cur}`")

    # Breadcrumbs
    def _nav_to_path(p: str):
        st.session_state["path_input"] = p
        # auto-refresh listing for better UX
        try:
            res = rpc("tool.invoke", {"name": "list_dir", "params": {"root_rel_path": p}}, id_=102)
            data = (res.get("result") or {}).get("data") or {}
            st.session_state["entries"] = data.get("entries", [])
            st.session_state["current_path"] = p
        except Exception:
            st.session_state["entries"] = []
            st.session_state["current_path"] = p

    parts = [seg for seg in cur.strip("/").split("/") if seg and seg != "."]
    crumb_labels = ["root"] + parts
    crumb_paths = ["."]
    acc = "."
    for seg in parts:
        acc = f"{acc}/{seg}".replace("//", "/")
        crumb_paths.append(acc)

    bc = st.container()
    with bc:
        cols = st.columns(max(1, len(crumb_labels)))
        for i, (lbl, pth) in enumerate(zip(crumb_labels, crumb_paths)):
            cols[i].button(lbl, key=f"crumb-{i}", on_click=_nav_to_path, args=(pth,))

    if entries:
        st.dataframe(
            [{"name": e["name"], "type": e["type"], "size": e.get("size")} for e in entries],
            use_container_width=True
        )
    else:
        st.info("No entries yet — click **List Directory**.")

    st.markdown("**Quick Actions**")
    sel = st.text_input("Select file/folder name", key="sel_name", value="")

    def _go_into_folder():
        base = st.session_state.get("current_path", cur)
        name = st.session_state.get("sel_name", "")
        newp = f"{str(base).rstrip('/')}/{name}".replace("//", "/")
        st.session_state["path_input"] = newp

    st.button("Go into folder", on_click=_go_into_folder)

    read_sel = st.text_input("Read file (relative to current)", value="")
    if st.button("Read file") and read_sel:
        target = f"{cur.rstrip('/')}/{read_sel}".replace("//", "/")
        try:
            res = rpc("tool.invoke", {"name": "read_file", "params": {"root_rel_path": target}}, id_=3)
            data = (res.get("result") or {}).get("data") or {}
            st.session_state["read_path"] = target
            st.session_state["read_content"] = data.get("content", "")
            st.success(f"Read: {target}")
        except Exception as e:
            st.error(f"Read failed: {e}")

with col_right:
    st.subheader("📝 Editor")
    rp = st.text_input("File to write (relative path)", value=st.session_state.get("read_path", "notes/hello.txt"))
    content = st.text_area("Content", value=st.session_state.get("read_content", ""), height=400)
    if st.button("Save file"):
        try:
            res = rpc("tool.invoke", {"name": "write_file", "params": {"root_rel_path": rp, "content": content}}, id_=4)
            st.success(f"Saved: {rp}")
        except Exception as e:
            st.error(f"Write failed: {e}")

    st.markdown("---")
    st.subheader("🔎 Raw JSON playground")
    method = st.text_input("Method", value="tool.invoke")
    params_raw = st.text_area("Params (JSON)", value=json.dumps({
        "name": "list_dir", "params": {"root_rel_path": "."}
    }, indent=2), height=200)
    if st.button("Send RPC"):
        try:
            params = json.loads(params_raw) if params_raw.strip() else {}
            res = rpc(method, params=params, id_=999)
            st.code(json.dumps(res, indent=2), language="json")
        except Exception as e:
            st.error(f"RPC failed: {e}")

    st.markdown("---")
    st.header("🧪 LLM Quick Test (Ollama)")
    llm_prompt = st.text_area(
        "Prompt",
        value="Summarize what this app does in 2 sentences.",
        height=120
    )
    include_ctx = st.checkbox("Include MCP context", value=True, help="Ground the model with what this app actually does")
    stream_mode = st.checkbox("Stream via /api/chat", value=True)
    if st.button("Generate with Ollama"):
        try:
            system_ctx = None
            if include_ctx:
                try:
                    desc = rpc("mcp.describe", id_=777)
                    tools_text = json.dumps(desc.get("result", {}), indent=2)
                except Exception:
                    tools_text = "(could not fetch mcp.describe)"
                system_ctx = (
                    "You are summarizing a Streamlit app that is an MCP (Model Context Protocol) visual client. "
                    f"The app connects to an MCP endpoint at {mcp_url} and exposes tools from the server. "
                    "Only describe the capabilities you see here; do not invent unrelated product features.\n\n"
                    f"MCP Capabilities JSON:\n{tools_text}\n\n"
                )

            if stream_mode:
                # Build chat messages and stream
                messages = []
                if system_ctx:
                    messages.append({"role": "system", "content": system_ctx})
                messages.append({"role": "user", "content": llm_prompt})
                ph = st.empty()
                buf = ""
                for chunk in ollama_chat_stream(messages, ollama_base, ollama_model, options={"temperature": 0.2}):
                    buf += chunk
                    ph.markdown(buf)
                st.subheader("Response")
                st.write(buf)
            else:
                out = ollama_generate(
                    llm_prompt,
                    ollama_model,
                    ollama_base,
                    system=system_ctx,
                    options={"temperature": 0.2}
                )
                st.subheader("Response")
                st.write(out)
        except Exception as e:
            st.error(f"Ollama call failed: {e}")

    st.markdown("---")
    st.header("🤖 Agent (Ollama + MCP)")
    st.caption("The model emits a JSON action per step: either a tool name with params, or 'final' with an answer.")

    task = st.text_area(
        "Task",
        value="Create a file notes/agent.txt with 'hello from agent', then list the notes folder, then read it.",
        height=120
    )
    max_steps = st.number_input("Max steps", min_value=1, max_value=8, value=3, step=1)

    if st.button("Run Agent"):
        tool_catalog = get_tools_for_prompt()
        system_preamble = f"""
You are a helpful agent that can call tools exposed over the Model Context Protocol (MCP).
You MUST respond using ONLY a single JSON object per step with this exact shape:

{{"action":"<tool name>|final","params":{{...}},"explanation":"short rationale"}}

- If you can answer without tools, set action to "final" and put the answer in "explanation".
- If you need a tool, set action to the tool name and put the arguments in "params".
- Available tools:
{tool_catalog}

Emit ONLY the JSON object. No prose outside the JSON.
"""
        prompt = system_preamble + "\nUser task: " + task + "\n"
        st.subheader("Agent transcript")

        for step in range(int(max_steps)):
            # Ask Ollama for the next action JSON
            try:
                resp = ollama_generate(prompt, ollama_model, ollama_base, options={"temperature": 0.2}).strip()
            except Exception as e:
                st.error(f"Ollama call failed: {e}")
                break

            st.markdown(f"**Step {step+1} — Model JSON:**")
            st.code(resp, language="json")

            # Parse JSON (robust: accept first valid object if multiple are returned)
            try:
                decoder = json.JSONDecoder()
                obj, end = decoder.raw_decode(resp.lstrip())
            except Exception:
                # Fallback: try per-line raw decode
                obj = None
                decoder = json.JSONDecoder()
                for line in resp.splitlines():
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        obj, end = decoder.raw_decode(line)
                        break
                    except Exception:
                        continue
                if obj is None:
                    st.error("Could not parse model JSON: ensure the model outputs a single JSON object per step.")
                    break

            action = obj.get("action")
            params = obj.get("params", {}) or {}
            explanation = obj.get("explanation", "")

            # Final?
            if action == "final":
                st.success("Final answer:")
                st.write(explanation)
                break

            # Invoke tool via MCP
            try:
                call = rpc("tool.invoke", {"name": action, "params": params}, id_=500 + step)
                observation = json.dumps(call.get("result", call), indent=2)
                st.markdown("**Observation:**")
                st.code(observation, language="json")
            except Exception as e:
                observation = f"Tool invocation failed: {e}"
                st.error(observation)

            # Feed back into the next step
            prompt += f"Model JSON:\n{resp}\nObservation:\n{observation}\nContinue.\n"
