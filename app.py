"""Streamlit UI for the AI-Powered Business Automation Assistant."""

from __future__ import annotations

import uuid

import pandas as pd
import streamlit as st

from src.automation import run_lead_automation_workflow
from src.config import load_settings
from src.database import Database
from src.knowledge_base import load_knowledge_base, retrieve_relevant_context
from src.llm_service import GeminiService
from src.validators import validate_lead_form

st.set_page_config(
    page_title="Codenixia AI | Business Automation Assistant",
    page_icon="🤖",
    layout="wide",
)

INTEREST_OPTIONS = [
    "AI & LLM Engineering Program",
    "Python & Business Workflow Automation Track",
    "Applied Data Analytics & BI Track",
    "Business AI & Automation Consulting",
    "General / Other Inquiry",
]

LEAD_STATUSES = ["New", "Contacted", "Qualified", "Closed"]


def _apply_custom_theme() -> None:
    """Apply an off-white and lavender theme across the app, sidebar, and chatbot."""
    st.markdown(
        """
        <style>
        /* Main off-white canvas */
        .stApp {
            background-color: #FAF9FE;
            color: #1E1B4B;
        }

        /* Soft lavender sidebar */
        section[data-testid="stSidebar"] {
            background-color: #F3F0FF;
            border-right: 1px solid #DDD6FE;
        }

        /* Sidebar service & course cards */
        .sidebar-card {
            background-color: #FFFFFF;
            border: 1px solid #DDD6FE;
            border-left: 4px solid #7C3AED;
            border-radius: 10px;
            padding: 10px 12px;
            margin-bottom: 8px;
            box-shadow: 0 1px 3px rgba(124, 58, 237, 0.08);
        }
        .sidebar-card-title {
            font-weight: 700;
            font-size: 0.92rem;
            color: #4C1D95;
            margin-bottom: 3px;
        }
        .sidebar-card-meta {
            font-size: 0.78rem;
            font-weight: 600;
            color: #6D28D9;
            margin-bottom: 3px;
        }
        .sidebar-card-desc {
            font-size: 0.80rem;
            color: #374151;
            line-height: 1.35;
        }

        /* Chat bubbles: crisp white for assistant, soft lavender for user */
        div[data-testid="stChatMessage"] {
            border-radius: 14px;
            padding: 12px 16px;
            margin-bottom: 10px;
            border: 1px solid #E5DEFF;
        }
        div[data-testid="stChatMessage"]:has(div[data-testid="stChatMessageAvatarAssistant"]) {
            background-color: #FFFFFF;
            border: 1px solid #DDD6FE;
            box-shadow: 0 2px 6px rgba(124, 58, 237, 0.06);
        }
        div[data-testid="stChatMessage"]:has(div[data-testid="stChatMessageAvatarUser"]) {
            background-color: #EDE9FE;
            border: 1px solid #C4B5FD;
        }

        /* Buttons & starter prompts */
        .stButton > button {
            background-color: #FFFFFF;
            color: #4C1D95;
            border: 1px solid #C4B5FD;
            border-radius: 10px;
            transition: all 0.15s ease;
        }
        .stButton > button:hover {
            background-color: #EDE9FE;
            border-color: #7C3AED;
            color: #2E1065;
        }

        /* Chat input styling */
        div[data-testid="stChatInput"] {
            background-color: #FFFFFF;
            border: 1.5px solid #C4B5FD;
            border-radius: 12px;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _init_session_state() -> None:
    if "session_id" not in st.session_state:
        st.session_state.session_id = str(uuid.uuid4())[:8]
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = [
            {
                "role": "assistant",
                "content": (
                    "Hello! I am the **Codenixia AI Business & Admissions Assistant**. "
                    "Ask me anything about our **training courses** or **company AI & automation services**, "
                    "and I will give you a clear, detailed breakdown."
                ),
                "topics": [],
            }
        ]
    if "admin_authenticated" not in st.session_state:
        st.session_state.admin_authenticated = False
    if "pending_prompt" not in st.session_state:
        st.session_state.pending_prompt = ""


def _render_sidebar(settings, llm: GeminiService, db: Database) -> None:
    with st.sidebar:
        st.markdown("## Codenixia Solutions")
        st.caption("AI, LLM & Business Automation Hub")

        st.markdown("### Company Services")
        services = [
            (
                "Custom AI Chatbots",
                "24/7 Support & Lead Q&A",
                "Intelligent assistants trained on your business docs, FAQs, and product catalog.",
            ),
            (
                "Workflow & Lead Automation",
                "CRM, Email & Webhooks",
                "Automated lead scoring, personalized email replies, and real-time team alerts.",
            ),
            (
                "AI & Data Consulting",
                "End-to-End Integration",
                "Custom dashboards, database pipelines, and cloud deployment for growing teams.",
            ),
        ]
        for title, meta, desc in services:
            st.markdown(
                f"""
                <div class="sidebar-card">
                    <div class="sidebar-card-title">{title}</div>
                    <div class="sidebar-card-meta">{meta}</div>
                    <div class="sidebar-card-desc">{desc}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        if st.button("Ask AI About Company Services", use_container_width=True):
            st.session_state.pending_prompt = (
                "Explain all the AI and automation services provided by Codenixia in detail, "
                "including pricing, timeline, and how businesses can get started."
            )

        st.divider()
        st.markdown("### Training Courses")
        courses = [
            (
                "AI & LLM Engineering Program",
                "12 Weeks • INR 24,999",
                "Prompting, Gemini/OpenAI APIs, RAG, AI Agents & live cloud deployment.",
            ),
            (
                "Python & Workflow Automation",
                "8 Weeks • INR 16,999",
                "REST APIs, Webhooks, automated email/CRM pipelines & AI lead processing.",
            ),
            (
                "Applied Data Analytics & BI",
                "10 Weeks • INR 19,999",
                "SQL, Python Pandas, interactive dashboards & automated KPI reporting.",
            ),
        ]
        for title, meta, desc in courses:
            st.markdown(
                f"""
                <div class="sidebar-card">
                    <div class="sidebar-card-title">{title}</div>
                    <div class="sidebar-card-meta">{meta}</div>
                    <div class="sidebar-card-desc">{desc}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        if st.button("Ask AI About All Courses", use_container_width=True):
            st.session_state.pending_prompt = (
                "Give me a detailed, easy-to-understand overview of all courses offered by Codenixia, "
                "including fees, duration, prerequisites, and what I will learn in each."
            )

        st.divider()
        metrics = db.get_metrics()
        with st.expander("System Status & Live Activity", expanded=False):
            if llm.is_configured:
                st.success(f"Gemini AI: Connected ({settings.gemini_model})")
            else:
                st.warning("Gemini AI: API Key Missing")

            st.success(f"SQLite DB: Active (`{settings.sqlite_db_path.name}`)")

            if settings.is_smtp_configured:
                st.success("Email Automation: SMTP Ready")
            else:
                missing_smtp = []
                if not settings.smtp_user:
                    missing_smtp.append("SMTP_USER")
                if not settings.smtp_password:
                    missing_smtp.append("SMTP_PASSWORD")
                st.info(
                    f"Email Automation: Simulation Mode (missing {', '.join(missing_smtp)} in .env)"
                )

            col1, col2 = st.columns(2)
            col1.metric("Leads", metrics["total_leads"])
            col2.metric("Chats", metrics["total_chats"])

        if st.button("Clear Chat Session", use_container_width=True):
            st.session_state.chat_history = st.session_state.chat_history[:1]
            st.session_state.session_id = str(uuid.uuid4())[:8]
            st.rerun()


def _render_chatbot_tab(db: Database, llm: GeminiService, kb_entries) -> None:
    st.subheader("AI Business & Course Assistant")
    st.caption(
        "Ask anything in plain language — get detailed, beginner-friendly answers grounded on Codenixia's knowledge base."
    )

    starter_cols = st.columns(4)
    starter_prompts = [
        "Explain all AI & LLM courses in detail",
        "What is the fee and syllabus of the AI program?",
        "What services does Codenixia provide for businesses?",
        "How do I enroll or book a free demo?",
    ]
    for col, prompt_text in zip(starter_cols, starter_prompts):
        if col.button(prompt_text, use_container_width=True):
            st.session_state.pending_prompt = prompt_text

    chat_container = st.container()
    with chat_container:
        for msg in st.session_state.chat_history:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])
                topics = msg.get("topics") or []
                if msg["role"] == "assistant" and topics:
                    with st.expander("Knowledge sources used"):
                        for topic in topics:
                            st.write(f"- {topic}")

    typed_input = st.chat_input("Ask a question about courses, pricing, or automation services...")
    user_query = typed_input or st.session_state.pending_prompt
    st.session_state.pending_prompt = ""

    if user_query:
        st.session_state.chat_history.append({"role": "user", "content": user_query, "topics": []})
        with chat_container:
            with st.chat_message("user"):
                st.markdown(user_query)

            context, matched_topics = retrieve_relevant_context(user_query, kb_entries, top_k=4)
            with st.chat_message("assistant"):
                with st.spinner("Preparing a detailed answer..."):
                    reply = llm.generate_chat_reply(
                        user_query=user_query,
                        context=context,
                        history=st.session_state.chat_history[:-1],
                    )
                st.markdown(reply)
                if matched_topics:
                    with st.expander("Knowledge sources used"):
                        for topic in matched_topics:
                            st.write(f"- {topic}")

        st.session_state.chat_history.append(
            {"role": "assistant", "content": reply, "topics": matched_topics}
        )
        db.log_chat(
            session_id=st.session_state.session_id,
            user_query=user_query,
            bot_response=reply,
            matched_topics=matched_topics,
        )


def _render_lead_capture_tab(settings, db: Database, llm: GeminiService) -> None:
    st.subheader("Lead Capture & Automated Follow-Up")
    st.caption(
        "Submitting this form stores your inquiry in SQLite and automatically triggers "
        "AI Lead Qualification + Email Notification workflows."
    )

    with st.form("lead_capture_form", clear_on_submit=True):
        col1, col2 = st.columns(2)
        name = col1.text_input("Full Name *", placeholder="e.g., Aarav Sharma")
        email = col2.text_input("Email Address *", placeholder="e.g., aarav@example.com")

        col3, col4 = st.columns(2)
        phone = col3.text_input("Phone Number (Optional)", placeholder="+91 98765 43210")
        interest = col4.selectbox("Area of Interest *", INTEREST_OPTIONS)

        message = st.text_area(
            "Your Inquiry / Requirements *",
            placeholder="Tell us about your learning goals or business automation requirements...",
            height=120,
        )
        submitted = st.form_submit_button("Submit Inquiry", type="primary", use_container_width=True)

    if submitted:
        errors = validate_lead_form(name, email, phone, interest, message)
        if errors:
            for err in errors:
                st.error(err)
            return

        with st.spinner("Saving lead & executing automation workflow..."):
            lead_id = db.create_lead(name=name, email=email, phone=phone, interest=interest, message=message)
            result = run_lead_automation_workflow(
                lead_id=lead_id,
                name=name,
                email=email,
                phone=phone,
                interest=interest,
                message=message,
                settings=settings,
                db=db,
                llm=llm,
            )

        st.success(f"Thank you, {name}! Your inquiry (#{lead_id}) has been submitted.")

        with st.container(border=True):
            st.markdown("#### Automation Workflow Execution Summary")
            m1, m2 = st.columns(2)
            m1.metric("AI Category", result.enrichment.category)
            m2.metric("AI Priority", result.enrichment.priority)
            st.write(f"**AI Lead Summary:** {result.enrichment.summary}")

            st.markdown("**Workflow Steps Executed:**")
            for step in result.steps:
                icon = "✅" if step["status"] == "SUCCESS" else ("⏭️" if step["status"] == "SKIPPED" else "❌")
                st.write(f"{icon} **{step['step']}** (`{step['status']}`): {step['details']}")

            with st.expander("Preview AI-Generated Follow-Up Reply"):
                st.text(result.enrichment.draft_reply)


def _render_admin_tab(settings, db: Database) -> None:
    st.subheader("Admin Dashboard & Activity Monitor")

    if not st.session_state.admin_authenticated:
        st.info("Enter the admin passcode to view leads, automation logs, and chat history.")
        if settings.admin_password in ("admin123", "change_me_to_secure_password"):
            st.caption(
                f"Current passcode: `{settings.admin_password}` (override via `ADMIN_PASSWORD` in `.env`)."
            )
        with st.form("admin_login_form"):
            entered_pw = st.text_input("Admin Passcode", type="password")
            login_btn = st.form_submit_button("Unlock Dashboard")
        if login_btn:
            if entered_pw == settings.admin_password:
                st.session_state.admin_authenticated = True
                st.rerun()
            else:
                st.error("Incorrect passcode.")
        return

    top_left, top_right = st.columns([5, 1])
    top_left.success("Authenticated as Admin")
    if top_right.button("Lock", use_container_width=True):
        st.session_state.admin_authenticated = False
        st.rerun()

    metrics = db.get_metrics()
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Total Leads", metrics["total_leads"])
    k2.metric("High-Priority Leads", metrics["high_priority_leads"])
    k3.metric("Chatbot Interactions", metrics["total_chats"])
    k4.metric("Successful Automations", metrics["successful_automations"])

    st.divider()
    st.markdown("### Captured Leads")
    leads = db.list_leads()
    if not leads:
        st.info("No leads captured yet. Submit a test inquiry in the Lead Capture tab.")
    else:
        leads_df = pd.DataFrame(leads)
        f1, f2 = st.columns(2)
        status_filter = f1.multiselect("Filter by Status", LEAD_STATUSES, default=LEAD_STATUSES)
        priority_filter = f2.multiselect("Filter by Priority", ["High", "Medium", "Low"], default=["High", "Medium", "Low"])

        filtered_df = leads_df[
            leads_df["status"].isin(status_filter) & leads_df["ai_priority"].isin(priority_filter)
        ]
        display_cols = [
            "id",
            "name",
            "email",
            "interest",
            "ai_category",
            "ai_priority",
            "status",
            "ai_summary",
            "created_at",
        ]
        st.dataframe(filtered_df[display_cols], use_container_width=True, hide_index=True)

        csv_data = filtered_df.to_csv(index=False).encode("utf-8")
        st.download_button(
            label="Export Filtered Leads to CSV",
            data=csv_data,
            file_name="captured_leads.csv",
            mime="text/csv",
        )

        with st.expander("Manage Individual Lead & View AI Draft Reply"):
            lead_options = {f"#{row['id']} — {row['name']} ({row['email']})": row for row in leads}
            selected_label = st.selectbox("Select Lead", list(lead_options.keys()))
            selected_lead = lead_options[selected_label]

            c_left, c_right = st.columns([2, 1])
            c_left.write(f"**Original Message:** {selected_lead['message']}")
            c_left.write(f"**AI Draft Reply:**\n\n{selected_lead['ai_draft_reply']}")

            new_status = c_right.selectbox(
                "Update Status",
                LEAD_STATUSES,
                index=LEAD_STATUSES.index(selected_lead["status"])
                if selected_lead["status"] in LEAD_STATUSES
                else 0,
            )
            if c_right.button("Save Status", use_container_width=True):
                db.update_lead_status(selected_lead["id"], new_status)
                st.success(f"Updated lead #{selected_lead['id']} to {new_status}")
                st.rerun()

    st.divider()
    col_auto, col_chat = st.columns(2)

    with col_auto:
        st.markdown("### Automation Activity Logs")
        auto_logs = db.list_automation_logs(limit=50)
        if auto_logs:
            auto_df = pd.DataFrame(auto_logs)[
                ["id", "lead_id", "step_name", "status", "details", "created_at"]
            ]
            st.dataframe(auto_df, use_container_width=True, hide_index=True)
        else:
            st.info("No automation executions recorded yet.")

    with col_chat:
        st.markdown("### Recent Chatbot Logs")
        chat_logs = db.list_chat_logs(limit=50)
        if chat_logs:
            chat_df = pd.DataFrame(chat_logs)[
                ["id", "session_id", "user_query", "matched_topics", "created_at"]
            ]
            st.dataframe(chat_df, use_container_width=True, hide_index=True)
        else:
            st.info("No chatbot conversations recorded yet.")


def main() -> None:
    _init_session_state()
    _apply_custom_theme()
    settings = load_settings()
    db = Database(settings.sqlite_db_path)
    llm = GeminiService(settings)
    kb_entries = load_knowledge_base()

    _render_sidebar(settings, llm, db)

    st.title("AI-Powered Business Automation Assistant")
    st.caption(
        "Interactive AI Assistant • Automated Lead Qualification & Email Workflow • SQLite Persistence • Admin Dashboard"
    )

    tab_chat, tab_lead, tab_admin = st.tabs(
        ["💬 AI Assistant", "📝 Lead Capture", "📊 Admin Dashboard"]
    )

    with tab_chat:
        _render_chatbot_tab(db, llm, kb_entries)

    with tab_lead:
        _render_lead_capture_tab(settings, db, llm)

    with tab_admin:
        _render_admin_tab(settings, db)


if __name__ == "__main__":
    main()
