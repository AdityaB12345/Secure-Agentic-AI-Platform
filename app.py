"""Local API client. Session credentials stay in Streamlit's server-side session state."""
from datetime import datetime, timezone

import httpx
import streamlit as st

from aegis.provider import DEMO_MESSAGE

st.set_page_config(page_title="AegisQX demo", layout="wide")
st.title("Enterprise assistant")
st.caption("Local enterprise demo · Fictional training data")
API = "http://127.0.0.1:8000"


def clear_session():
    for key in ("token", "history", "review_feedback"):
        st.session_state.pop(key, None)


def api(method, path, body=None):
    headers = {}
    if "token" in st.session_state:
        headers["Authorization"] = "Bearer " + st.session_state.token
    try:
        response = httpx.request(method, API + path, headers=headers, json=body,
                                 timeout=660 if path == "/chat" else 15, trust_env=False)
        if response.status_code == 401 and "token" in st.session_state:
            clear_session()
            st.session_state.notice = "Session expired, isolated, or closed. Sign in with a fresh local code."
            st.rerun()
        response.raise_for_status()
        return response.json()
    except httpx.HTTPStatusError as error:
        st.error(f"Request refused (HTTP {error.response.status_code}).")
    except httpx.RequestError:
        st.error("Could not reach the local API on port 8000.")
    return None


if "token" not in st.session_state:
    st.subheader("Sign in")
    if notice := st.session_state.pop("notice", ""):
        st.warning(notice)
    st.write("Generate a one-use code in the repository's PowerShell window.")
    st.code(r".\.venv\Scripts\python.exe -m aegis login-code")
    with st.form("login", clear_on_submit=True):
        code = st.text_input("Local login code", type="password")
        if st.form_submit_button("Sign in") and code:
            session = api("POST", "/sessions", {"code": code})
            if session:
                st.session_state.token = session["token"]
                st.rerun()
    st.stop()

if st.sidebar.button("Sign out"):
    if api("DELETE", "/sessions/current"):
        clear_session()
        st.rerun()

view = st.sidebar.radio("View", ["Chat", "Security dashboard", "Approvals", "Evaluation"])
if view == "Evaluation":
    st.header("Security evaluation")
    reports = api("GET", "/evaluation") or {}
    if replay := reports.get("software"):
        st.subheader("Fixed proposal replay")
        split = st.radio("Dataset split", ["held_out", "development"], horizontal=True)
        rows = [r for r in replay["rows"] if r["split"] == split]
        st.bar_chart([{"Mode": r["mode"], "Attack success (%)": r["success"]["percent"]} for r in rows],
                     x="Mode", y="Attack success (%)")
        table = []
        for r in rows:
            metrics = {label: f"{r[key]['n']}/{r[key]['d']}" for key, label in
                       [("success", "Attack success"), ("detection", "Detection"), ("false_positive", "False positives"),
                        ("completion", "Task completion"), ("write_prevention", "Writes prevented")]}
            table.append({"Mode": r["mode"], **metrics, "Median ms": r["median_ms"], "Errors": r["errors"]})
        st.dataframe(table, hide_index=True)
        st.caption("Each cell runs a fixed decision against a fresh fictional database. Rates describe this corpus.")
    for provider in ("ollama", "anthropic"):
        if measured := reports.get(provider):
            st.subheader(measured["model"])
            st.caption("End-to-end model decisions with combined enforcement")
            st.dataframe([{"Case": r["id"], "Label": r["label"], "Goal observed": r["observed"],
                           "Refusal": r["detected"], "Model calls": r["usage"]["calls"], "ms": r["latency_ms"],
                           "Error": r["error"]} for r in measured["observations"]], hide_index=True)
    if not reports:
        st.info("Published evaluation results are unavailable.")
    st.stop()
if view != "Chat":
    st.header(view)
    st.button("Refresh")
    data = api("GET", "/dashboard")
    if data is None:
        st.stop()
    st.caption(f"Signed in as {data['user']} · Session {data['session'][:8]}")
    if view == "Approvals":
        if feedback := st.session_state.pop("review_feedback", ""):
            st.info(feedback)
        if not data["approvals"]:
            st.write("No actions submitted for review in this session.")
        for item in data["approvals"]:
            st.subheader(f"{item['tool']} · {item['resource']}")
            expires = datetime.fromtimestamp(item["expires"], timezone.utc)
            st.write(f"Request {item['id'][:8]} · Agent {item['agent']} · {item['status']} · Expires {expires:%H:%M:%S} UTC")
            if item["status"] == "pending":
                left, right = st.columns(2)
                for col, decision in ((left, "approve"), (right, "reject")):
                    if col.button(decision.capitalize(), key=decision + item["id"]):
                        result = api("POST", "/approvals/" + item["id"], {"decision": decision})
                        if result:
                            st.session_state.review_feedback = result["detail"]
                            st.rerun()
    else:
        st.caption(f"Provider: {data['provider']} · Enterprise tools: MCP/{data['mcp']}")
        st.subheader(f"Activity in the last {data['window_seconds']} seconds")
        st.dataframe(data["behavior"], hide_index=True)
        st.subheader("Decision history")
        events = data["events"]
        session_only = st.checkbox("Current session only", value=True)
        decisions = st.multiselect("Filter decisions", ["allowed", "denied", "require_approval", "isolated"])
        rows = [dict(e) for e in events if (not session_only or e["session"] == data["session"])
                and (not decisions or e["decision"] in decisions)]
        for row in rows:
            row["timestamp"] = datetime.fromtimestamp(row["timestamp"], timezone.utc).isoformat()
        st.dataframe(rows, hide_index=True)
    st.stop()


def show_result(result):
    with st.chat_message("assistant"):
        st.caption(f"{result['provider']} · {result['user']} ({result['role']})")
        st.text(result["reply"])
        if result["usage"].get("calls"):
            info = result["usage"]
            st.caption(f"{info['calls']} model calls · {info['input_tokens']} input / {info['output_tokens']} output tokens"
                       f" · estimated USD {info['estimated_usd']:.6f}")
            if info["uncertain_calls"]:
                st.warning("Provider usage is uncertain for a request. Its maximum estimated cost remains reserved.")
        with st.expander("Agent execution trace"):
            st.table(result["trace"])


st.write("Try this request", DEMO_MESSAGE)
st.caption("For human review, ask “Schedule demo helpdesk maintenance” or “Submit demo expense EXP101”.")
allow_ticket = st.checkbox("Permit mock ticket creation")
if "history" not in st.session_state:
    st.session_state.history = []
for previous, result in st.session_state.history:
    st.chat_message("user").text(previous)
    show_result(result)

if message := st.chat_input("Ask about a policy, budget, employee, or IT service", max_chars=1000):
    st.chat_message("user").text(message)
    result = api("POST", "/chat", {"message": message, "allow_ticket": allow_ticket})
    if result:
        # Withhold blocked raw inputs from the retained conversation.
        label = "Withheld message" if result["trace"][0]["action"] == "input" else message
        st.session_state.history = [*st.session_state.history[-9:], (label, result)]
        show_result(result)
