import os
import sqlite3

import streamlit as st

from agent import MODEL, AgentError, run_turn
from tickets import list_tickets, new_database, save_ticket


def get_api_key():
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if key:
        return key
    try:
        return str(st.secrets.get("GEMINI_API_KEY", "")).strip()
    except FileNotFoundError:
        return ""


def show_chat(messages):
    for role, text, activity in messages:
        with st.chat_message("assistant" if role == "model" else "user"):
            st.text(text)
            if activity:
                with st.expander("Tool activity"):
                    for name, result in activity:
                        st.code(name, language=None)
                        st.json(result, expanded=False)


st.set_page_config(page_title="IT Service Desk Ticket Agent", page_icon="🎫")
st.title("IT Service Desk Ticket Agent")
st.caption("Find sample tickets, check status, or review a draft before saving it.")
state = st.session_state
if "database" not in state:
    state.database = new_database()
    state.messages = []
    state.draft = None
    state.last_ticket = None

with st.sidebar:
    st.header("Ticket database")
    st.caption("Fictional tickets for this browser session. Refreshing or resetting the session can remove new tickets.")
    st.dataframe(
        [{key: record[key] for key in ("id", "title", "status")}
         for record in list_tickets(state.database)],
        hide_index=True,
    )
    if st.button("Reset demo"):
        for field in ("database", "messages", "draft", "last_ticket"):
            state.pop(field, None)
        st.rerun()
    st.caption(f"Gemini model · {MODEL}")

key = get_api_key()
if not key:
    st.info("Set GEMINI_API_KEY in Streamlit Secrets or your environment to enable chat.")
if not state.messages:
    st.markdown("**Try asking** Is there already a ticket for Wi-Fi on the second floor? What’s its status?")

show_chat(state.messages)
if state.draft:
    st.subheader("Review ticket draft")
    st.text(f"Title: {state.draft.title}")
    st.text(f"Category: {state.draft.category}")
    st.text(state.draft.description)
    confirm, discard = st.columns(2)
    if confirm.button("Confirm and save", type="primary"):
        try:
            image, saved, created = save_ticket(state.database, state.draft)
        except sqlite3.Error:
            st.error("Could not save the ticket. You can try confirming again.")
        else:
            state.database = image
            state.last_ticket = saved["id"]
            state.draft = None
            message = f"Saved {saved['id']}: {saved['title']}." if created else (
                f"A matching ticket already exists: {saved['id']} ({saved['status']})."
            )
            state.messages = [*state.messages, ("model", message, [])][-20:]
            st.rerun()
    if discard.button("Discard draft"):
        state.draft = None
        state.messages = [*state.messages, ("model", "Draft discarded.", [])][-20:]
        st.rerun()

question = st.chat_input(
    "Describe a sample IT issue or ask for a ticket status",
    max_chars=1200,
    disabled=not key or state.draft is not None,
)
if question and question.strip():
    question = question.strip()
    try:
        with st.spinner("Checking the ticket database…"):
            history = [(role, text) for role, text, _ in state.messages]
            reply, draft, activity = run_turn(
                key, state.database, history, question, state.last_ticket
            )
    except (AgentError, sqlite3.Error) as error:
        with st.chat_message("user"):
            st.text(question)
        st.error(str(error))
    else:
        state.messages = [
            *state.messages, ("user", question, []), ("model", reply, activity)
        ][-20:]
        state.draft = draft
        st.rerun()
