# IT Service Desk Ticket Agent

Module 05 project demonstrating Gemini function calling, a bounded agent loop,
SQLite, session memory, and human approval for ticket creation.

## Run locally

Use Python 3.12. Set `GEMINI_API_KEY` in your environment or in a local
`.streamlit/secrets.toml` file. Keep the key and the secrets file out of GitHub.

```toml
GEMINI_API_KEY = "YOUR_KEY_HERE"
```

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

For an optional hosted demo, open Streamlit Community Cloud, select
`kwabenaagyei21/it-service-desk-agent`, branch `main`, and main file `app.py`.
Choose Python 3.12 if available. Add the key under **Advanced settings → Secrets**.
Module 05 lists the GitHub repository and a LinkedIn post as its deliverables.

## Workflow

Gemini receives the user request and a list of three function declarations. The
agent executes permitted functions and sends their results back to Gemini. The
chat shows the reply and an expandable **Tool activity** record.

| Tool | Effect |
|---|---|
| `search_tickets` | Ranks sample SQLite tickets by title and description keywords. |
| `get_ticket` | Reads one SQLite ticket by ID. |
| `draft_ticket` | Prepares a preview after the agent calls search. The app checks for an open ticket with the same title and category. |

**Confirm and save** is implemented in the app, outside the model's tool list.
The draft preview shows the title, category, and description for review. Saving
checks for the exact-title duplicate again and inserts a new ticket as open.
**Discard draft** clears the draft without writing to SQLite.

The app keeps recent messages, the most recently confirmed ticket ID, and the
SQLite database snapshot in Streamlit session state. The database starts with
three fictional records for each new session. Use fictional details because app
messages and selected ticket records are sent to the Gemini API.

The agent allows up to three tool rounds per message and up to three calls per
round. Its keyword search can miss related tickets worded differently. Ticket
classification is a model suggestion that the user reviews in the preview.
This demo uses a small Python tool loop with the Gemini REST API. Frameworks
such as LangGraph or the Google Agent Development Kit can help when workflows
need durable checkpoints, more complex routing, or integrations across services.

## Live demo checks

1. Ask **Is there already a second-floor Wi-Fi outage ticket? Look it up and tell me
   its current status.** Expect `IT-0001`, which is open. Expand **Tool activity**
   to see what the agent called.
2. Ask **Open a ticket for a third-floor conference room projector that stopped
   displaying HDMI. It began at 10 a.m. and affects everyone in the room.**
   Expect an incident draft. Check the sidebar and verify there are still three
   tickets. Click **Confirm and save** to add the new record.
3. Ask **What is the status of the ticket I just created?** Expect the newly saved
   ticket number and its open status.
4. Draft a different ticket and click **Discard draft**. Check that the sidebar
   ticket count stays the same.
