<<<<<<< HEAD
# AI-Powered Business Automation Assistant

An end-to-end **AI Business & Admissions Assistant** built with **Streamlit**, **Google Gemini API**, and **SQLite**. It handles grounded customer Q&A, lead capture, AI-powered lead qualification, automated email/webhook notifications, and an admin operations dashboard.

---

## Key Features

1. **AI Assistant / Chatbot (`src/llm_service.py`, `src/knowledge_base.py`)**
   - Answers course, pricing, admissions, and consulting questions grounded on a structured business knowledge base (`data/knowledge_base.json`).
   - Displays the exact knowledge topics retrieved for each response.
   - Logs all conversations to SQLite (`chat_logs`).

2. **Lead Capture System (`app.py`, `src/validators.py`)**
   - Validates name, email format, phone number, selected interest, and inquiry message.
   - Stores submitted leads persistently in SQLite (`leads`).

3. **Working Automation Workflow (`src/automation.py`)**
   - Automatically triggers upon lead submission:
     1. **AI Lead Enrichment**: Uses Gemini (structured JSON output) to classify category, assign priority (`High`/`Medium`/`Low`), write a 1-sentence internal summary, and draft a personalized email reply.
     2. **User Confirmation Email**: Sends the personalized confirmation email via SMTP (`STARTTLS`) when SMTP credentials are configured.
     3. **Admin Alert Email**: Notifies the business owner/admin with lead details and AI priority.
     4. **Optional Webhook**: Posts a JSON payload to Slack/Discord/Zapier/Make if `WEBHOOK_URL` is configured.
   - Every step (`SUCCESS`, `SKIPPED`, or `FAILED`) is recorded in `automation_logs`.

4. **Admin Dashboard (`app.py`)**
   - Protected by a configurable admin passcode (`ADMIN_PASSWORD`).
   - Displays live KPIs, filterable leads table, lead status management (`New` → `Contacted` → `Qualified` → `Closed`), AI draft reply viewer, CSV export, automation execution logs, and chatbot logs.

---

## Architecture Diagram

See also [`docs/architecture.svg`](docs/architecture.svg).

```mermaid
flowchart LR
    U[User / Admin Browser] --> ST[Streamlit App - app.py]
    ST --> KB[Knowledge Retrieval - knowledge_base.py]
    ST --> DB[(SQLite - assistant.db)]
    ST --> AUTO[Automation Engine - automation.py]
    KB --> GEMINI[Google Gemini API - llm_service.py]
    AUTO --> GEMINI
    AUTO --> SMTP[SMTP Email / Webhook]
    AUTO --> DB
```

---

## Technology Stack

- **Frontend / App Framework:** Python, Streamlit
- **AI / LLM Integration:** Google Gemini API (`google-genai`)
- **Knowledge Retrieval:** Keyword-weighted JSON context retrieval
- **Database:** SQLite (`sqlite3`)
- **Automation:** Python `smtplib` (STARTTLS), `requests` (Webhooks), Gemini JSON enrichment
- **Testing:** `unittest` / `pytest`

---

## Project Structure

```text
codenixia-ai-assistant/
├── app.py                     # Streamlit UI (Chatbot, Lead Form, Admin Dashboard)
├── data/
│   └── knowledge_base.json    # Structured business & course knowledge base
├── docs/
│   └── architecture.svg       # System architecture diagram
├── src/
│   ├── __init__.py
│   ├── automation.py          # Lead -> AI enrichment -> Email/Webhook -> Logging
│   ├── config.py              # Reads .env and Streamlit st.secrets
│   ├── database.py            # SQLite schema & CRUD operations
│   ├── knowledge_base.py      # Lightweight retrieval over knowledge_base.json
│   ├── llm_service.py         # Gemini chat & structured lead enrichment
│   └── validators.py          # Lead form input validation
├── tests/
│   └── test_core.py           # Unit & integration tests
├── .env.example               # Environment variable template
├── .gitignore
├── requirements.txt
└── README.md
```

---

## Local Setup Instructions

1. **Clone the repository**
   ```bash
   git clone <your-repo-url>
   cd codenixia-ai-assistant
   ```

2. **Create and activate a virtual environment**
   ```bash
   python -m venv .venv
   # Windows PowerShell:
   .venv\Scripts\Activate.ps1
   # macOS / Linux:
   source .venv/bin/activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables**
   Copy `.env.example` to `.env` and fill in your credentials:
   ```bash
   cp .env.example .env
   ```
   Required / optional variables:
   - `GEMINI_API_KEY`: Your Google AI Studio Gemini API key.
   - `GEMINI_MODEL`: Defaults to `gemini-2.5-flash`.
   - `ADMIN_PASSWORD`: Passcode to unlock the Admin Dashboard (default: `admin123`).
   - `SQLITE_DB_PATH`: Path to SQLite file (default: `data/assistant.db`).
   - `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `ADMIN_EMAIL`: Optional Gmail/SMTP credentials for live email automation.
   - `WEBHOOK_URL`: Optional Slack/Discord/Zapier webhook URL.

5. **Run unit tests**
   ```bash
   python -m unittest discover -s tests -v
   ```

6. **Start the application**
   ```bash
   streamlit run app.py
   ```

---

## Deploying Live (Streamlit Community Cloud)

1. Push this repository to **GitHub** (ensure `.env` is ignored and never committed).
2. Go to [share.streamlit.io](https://share.streamlit.io/) and click **New app**.
3. Select your repository, branch, and set **Main file path** to `app.py`.
4. Open **Advanced settings → Secrets** and paste your configuration in TOML format:
   ```toml
   GEMINI_API_KEY = "your-gemini-api-key"
   GEMINI_MODEL = "gemini-2.5-flash"
   ADMIN_PASSWORD = "your-strong-admin-password"
   SMTP_HOST = "smtp.gmail.com"
   SMTP_PORT = 587
   SMTP_USER = "your-email@gmail.com"
   SMTP_PASSWORD = "your-gmail-app-password"
   ADMIN_EMAIL = "your-email@gmail.com"
   ```
5. Click **Deploy** and test the public URL in an incognito browser window.

---

## Live Demo Link
- **Hosted URL:** *(Add your Streamlit Community Cloud URL after deployment)*
=======
# Codenixia-AI-Powered-Bussiness-Assistant-
>>>>>>> 696eb3707e9cb2b05fcbb3ed5610ce3a541d7757
