"""Streamlit screens for the AI Interviewer app."""

import html
import time

import streamlit as st

from ai_helpers import make_next_question, make_questions, score_interview
from avatar import create_interviewer, get_conversation_text, get_minutes_left
from auth import render_login, render_signup
from utils import (
    INTERVIEW_DURATION_MINUTES,
    MAX_INTERVIEW_QUESTIONS,
    MIN_INTERVIEW_QUESTIONS,
    clean_one_line,
    read_resume,
)
from landing import render_landing

st.set_page_config(
    page_title="AI Interview Preparation Platform",
    layout="centered",
)


view = st.query_params.get("view")
if view == "login":
    render_login()
    st.stop()
if view == "signup":
    render_signup()
    st.stop()
if view != "interview":
    render_landing()
    st.stop()
if (
    st.query_params.get("demo") != "1"
    and not st.session_state.get("authenticated_email")
):
    render_login()
    st.stop()

PRIYA_AVATAR = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96">
<defs><linearGradient id="pg" x1="0" y1="0" x2="1" y2="1">
<stop stop-color="#3b82f6"/><stop offset="1" stop-color="#1d4ed8"/></linearGradient></defs>
<circle cx="48" cy="48" r="48" fill="url(#pg)"/>
<text x="48" y="62" text-anchor="middle" font-family="Manrope, Arial, sans-serif" font-size="42"
      font-weight="800" fill="#fff">P</text>
</svg>"""
USER_AVATAR = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96">
<circle cx="48" cy="48" r="48" fill="#eff6ff"/>
<circle cx="48" cy="34" r="14" fill="none" stroke="#2563eb" stroke-width="5"/>
<path d="M20 82c2-16 13-25 28-25s26 9 28 25" fill="none"
      stroke="#2563eb" stroke-width="5" stroke-linecap="round"/>
</svg>"""


def apply_dashboard_styles():
    # One product, one look: the landing page's white, blue and Manrope,
    # with the interview framed as a single centred chat card.
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&display=swap');
        :root { --blue: #2563eb; --blue-dark: #1d4ed8; --navy: #0f172a; --slate: #64748b;
                --line: #e2e8f0; --soft: #f8fbff; --card-w: 600px; --gutter: 28px; }
        html, body, [class*="st-"], button, input, textarea { font-family: "Manrope", Arial, sans-serif; }
        [data-testid="stIconMaterial"], span[class*="material-symbols"], .material-symbols-rounded { font-family: "Material Symbols Rounded" !important; }
        [data-testid="stAppViewContainer"] {
            color: var(--navy);
            background:
                radial-gradient(760px 420px at 50% -8%, #dbeafe 0%, rgba(219,234,254,0) 70%),
                linear-gradient(180deg, #f3f7fd 0%, #eaf0f9 100%);
        }
        [data-testid="stSidebar"] { display: none; }
        [data-testid="stHeader"] { background: transparent; }
        [data-testid="stToolbar"], [data-testid="stStatusWidget"], [data-testid="stDecoration"], [data-testid="stAppDeployButton"] { display: none !important; }
        [data-testid="stMainBlockContainer"] {
            position: relative; max-width: var(--card-w); margin: var(--gutter) auto 0;
            min-height: calc(100vh - var(--gutter) - 112px); padding: 0 22px 1.2rem;
            border-radius: 20px 20px 0 0; background: #fff;
            border: 1px solid #dbe3ef; border-bottom: 0;
            box-shadow: 0 -2px 0 rgba(15,23,42,0), 0 4px 12px rgba(15, 23, 42, .04);
        }
        [data-testid="stMainBlockContainer"] > div > [data-testid="stVerticalBlock"] { gap: .6rem; }
        .st-key-cardhead { position: sticky; top: 0; z-index: 5; margin: 0 -22px 14px !important; padding: 22px 22px 22px !important; min-height: 88px !important; box-sizing: border-box; }
        .st-key-cardhead > div { padding: 0 !important; margin: 0 !important; }
        .st-key-cardhead::before { content: ""; position: absolute; z-index: -1; top: 0; bottom: 0; left: 0; width: calc(100% + 44px);
                                   background: rgba(255,255,255,.96); border-bottom: 1px solid var(--line); border-radius: 20px 20px 0 0; }
        .st-key-cardhead [data-testid="stMarkdownContainer"] > div, .st-key-cardhead .card-head { margin: 0; }
        .st-key-cardhead [data-testid="stMarkdownContainer"] p { margin: 0; }
        .st-key-cardhead [data-testid="stVerticalBlock"] { gap: .45rem; }
        .st-key-cardhead button { min-height: 32px; font-size: 12.5px; border-radius: 9px; }
        .card-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
        .msg { display: flex; align-items: flex-end; gap: 10px; margin: 2px 0; }
        .msg.me { flex-direction: row-reverse; }
        .av { display: grid; flex: 0 0 34px; width: 34px; height: 34px; place-items: center; border-radius: 50%;
              color: #fff; font-size: 15px; font-weight: 800; background: linear-gradient(180deg, #3b82f6, #1d4ed8);
              box-shadow: 0 6px 14px rgba(37,99,235,.28); }
        .av.user { background: #eff6ff; border: 1px solid #dbeafe; box-shadow: none; }
        .av.user svg { width: 18px; height: 18px; }
        .bubble { max-width: 82%; padding: 10px 14px 11px; border-radius: 16px; border-bottom-left-radius: 5px;
                  background: #f1f5f9; border: 1px solid #e8eef6; color: var(--navy); font-size: 14.5px; line-height: 1.55; }
        .msg.me .bubble { border-radius: 16px; border-bottom-right-radius: 5px; color: #fff; font-weight: 600; border: 0;
                  background: linear-gradient(180deg, #3b82f6 0%, #2563eb 100%);
                  box-shadow: 0 8px 16px -4px rgba(37,99,235,.45), inset 0 1px 1px rgba(255,255,255,.3); }
        .bubble .who { margin-bottom: 4px; }
        .bubble.wait { padding: 12px 14px; }
        .brand { display: flex; align-items: center; gap: 11px; }
        .brand-mark { display: grid; width: 36px; height: 36px; place-items: center; border-radius: 10px;
                      background: var(--blue); box-shadow: 0 8px 20px rgba(37,99,235,.18); }
        .brand-mark svg { width: 20px; height: 20px; }
        .brand strong { display: block; color: var(--navy); font-size: 15px; font-weight: 800; letter-spacing: -.01em; line-height: 1.15; }
        .brand small { display: flex; align-items: center; gap: 6px; margin-top: 3px; color: var(--slate);
                       font-size: 10px; font-weight: 800; letter-spacing: .08em; }
        .brand small i { width: 7px; height: 7px; border-radius: 50%; background: #22c55e; box-shadow: 0 0 0 3px #dcfce7; }
        .chip { display: inline-flex; align-items: center; gap: 8px; height: 34px; padding: 0 12px 0 7px;
                border: 1px solid #dbeafe; border-radius: 999px; background: var(--soft);
                color: #1e3a8a; font-size: 12px; font-weight: 700; white-space: nowrap; max-width: 240px; overflow: hidden; text-overflow: ellipsis; }
        .chip span { display: grid; width: 22px; height: 22px; place-items: center; border-radius: 50%; background: #dbeafe; flex: 0 0 22px; }
        .chip svg { width: 12px; height: 12px; }
        .intro { margin: 6px 0 2px; color: var(--slate); font-size: 14px; line-height: 1.6; }
        .minutes { display: inline-flex; align-items: center; gap: 7px; margin: 2px 0 10px; padding: 6px 11px;
                   border: 1px solid #dbeafe; border-radius: 999px; background: var(--soft);
                   color: #3b628e; font-size: 11.5px; font-weight: 700; }
        .minutes b { color: var(--navy); font-weight: 800; } .minutes svg { width: 13px; height: 13px; }
        [data-testid="stMain"] p, [data-testid="stMain"] li, [data-testid="stMain"] label, [data-testid="stMain"] h1,
        [data-testid="stMain"] h2, [data-testid="stMain"] h3, [data-testid="stMain"] [data-testid="stWidgetLabel"],
        [data-testid="stMain"] [data-testid="stMarkdownContainer"] { color: var(--navy); }
        [data-testid="stMain"] h1 { font-size: 24px; font-weight: 800; letter-spacing: -.5px; padding: 0; }
        [data-testid="stCaptionContainer"], [data-testid="stMain"] [data-testid="stCaptionContainer"] p { color: var(--slate); }
        [data-testid="stHorizontalBlock"] { align-items: center; }

        [data-testid="stChatMessage"] { margin: 0; padding: 0; gap: 10px; background: transparent; border: 0; box-shadow: none; }
        [data-testid="stChatMessage"] img { width: 2.15rem; height: 2.15rem; border-radius: 50%; object-fit: cover;
                                             border: 2px solid #fff; box-shadow: 0 0 0 1px var(--line), 0 6px 14px rgba(15,23,42,.08); }
        [data-testid="stChatMessageContent"] { padding: 11px 15px; max-width: 86%; border-radius: 16px; border-top-left-radius: 5px;
            background: #f1f5f9; border: 1px solid #e8eef6; }
        [data-testid="stChatMessage"] p { color: var(--navy); font-size: 14.5px; line-height: 1.55; margin: 0; }
        .who { display: block; margin: 0 0 3px; color: var(--blue); font-size: 10px; font-weight: 800; letter-spacing: .09em; }
        [class*="st-key-umsg"] [data-testid="stChatMessage"] { flex-direction: row-reverse; }
        [class*="st-key-umsg"] [data-testid="stChatMessageContent"] { border-radius: 16px; border-bottom-right-radius: 5px;
            background: linear-gradient(180deg, #3b82f6 0%, #2563eb 100%); border: 0;
            box-shadow: 0 8px 16px -4px rgba(37,99,235,.45), inset 0 1px 1px rgba(255,255,255,.3); }
        [class*="st-key-umsg"] [data-testid="stChatMessage"] p { color: #fff; font-weight: 600; }
        .typing { display: inline-flex; align-items: center; gap: 4px; height: 20px; }
        .typing i { width: 6px; height: 6px; border-radius: 50%; background: #94a3b8; animation: pulse 1.4s ease-in-out infinite; }
        .typing i:nth-child(2) { animation-delay: .2s; } .typing i:nth-child(3) { animation-delay: .4s; }
        @keyframes pulse { 0%, 100% { opacity: .3; transform: scale(.85); } 50% { opacity: 1; transform: scale(1); } }

        [data-testid="stBottom"], [data-testid="stBottom"] > div { background: transparent; }
        [data-testid="stBottom"] { padding-bottom: var(--gutter); }
        [data-testid="stBottomBlockContainer"] { max-width: var(--card-w); margin: 0 auto; padding: 6px 18px 18px;
            background: #fff; border: 1px solid #dbe3ef; border-top: 0; border-radius: 0 0 20px 20px;
            box-shadow: 0 30px 60px -24px rgba(15,23,42,.22); }
        [data-testid="stChatInput"] { border: 1px solid #cbd5e1; border-radius: 14px; background: var(--soft); box-shadow: none; }
        [data-testid="stChatInput"]:focus-within { border-color: #93c5fd; background: #fff; box-shadow: 0 0 0 3px rgba(37,99,235,.12); }
        [data-testid="stChatInput"] textarea { color: var(--navy); background: transparent; }
        [data-testid="stChatInput"] textarea::placeholder { color: #94a3b8; }
        [data-testid="stChatInput"] button { color: #fff; background: var(--blue); border-radius: 10px; }
        [data-testid="stTextInput"] input, [data-testid="stTextArea"] textarea { color: var(--navy); background: #fff; border-color: #cbd5e1; }

        [data-testid="stMain"] button { min-height: 38px; border-radius: 10px; border: 1px solid var(--line);
            color: #1e293b; background: #fff; font-weight: 700; font-size: 13px;
            transition: border-color .18s ease, box-shadow .18s ease, transform .18s ease, color .18s ease; }
        [data-testid="stMain"] button:hover { border-color: #bfdbfe; box-shadow: 0 8px 18px rgba(15,23,42,.06); color: var(--blue-dark); transform: translateY(-1px); }
        [data-testid="stMain"] button[kind="primary"] { border-color: var(--blue); color: #fff; background: var(--blue);
            box-shadow: 0 8px 20px rgba(37,99,235,.18); }
        [data-testid="stMain"] button[kind="primary"]:hover { border-color: var(--blue-dark); background: var(--blue-dark); color: #fff; }
        [data-testid="stFileUploader"] section { border: 1px dashed #bfdbfe; border-radius: 12px; background: #fafdff; }
        [data-testid="stMetric"], [data-testid="stExpander"] { border: 1px solid var(--line); border-radius: 12px; background: #fff; }
        [data-testid="stFileUploader"] section { border: 1px dashed #bfdbfe; border-radius: 14px; background: var(--soft); padding: 1rem; }
        [data-testid="stFileUploader"] { margin-top: 18px; }
        .st-key-resume_continue { margin-top: 6px; }
        .st-key-choose { margin-top: 18px; }
        .st-key-choose [data-testid="stHorizontalBlock"] { gap: 16px; }
        [data-testid="stFileUploader"] section * { color: var(--navy); }
        [data-testid="stFileUploader"] section small, [data-testid="stFileUploader"] section span { color: var(--slate); }
        [data-testid="stFileUploader"] section button { background: #fff; }
        [data-testid="stMain"] [data-testid="stWidgetLabel"] p { font-weight: 700; font-size: 13px; }
        [data-testid="stAlert"] { border: 1px solid #dbeafe; border-radius: 12px; background: var(--soft); color: var(--navy); }
        [data-testid="stAlert"] * { color: var(--navy); }
        [data-testid="stMetric"] { padding: 14px 16px; border: 1px solid var(--line); border-radius: 14px; background: var(--soft); }
        [data-testid="stMetricLabel"] p { color: var(--slate); font-size: 12px; font-weight: 700; letter-spacing: .04em; text-transform: uppercase; }
        [data-testid="stMetricValue"] { color: var(--blue-dark); font-weight: 800; letter-spacing: -.5px; }
        [data-testid="stExpander"], [data-testid="stExpander"] details { border: 1px solid var(--line) !important; border-radius: 14px; background: #fff; }
        [data-testid="stExpander"] summary { padding: .7rem 1rem; font-weight: 700; }
        [data-testid="stExpander"] summary:hover { color: var(--blue-dark); }
        [data-testid="stMain"] h2, [data-testid="stMain"] h3 { font-size: 16px; font-weight: 800; letter-spacing: -.2px; margin-top: .4rem; padding: 0; }
        [data-testid="stMain"] [data-testid="stTextArea"] textarea { border-radius: 12px; font-size: 14px; }
        [data-testid="stMain"] [data-testid="stSpinner"] { color: var(--slate); }
        [data-testid="stLinkButton"] a { border-radius: 10px; border: 1px solid var(--line); color: #1e293b; font-weight: 700; background: #fff; }
        .stHorizontalBlock [data-testid="stCaptionContainer"] { line-height: 1.45; }
        @media (max-width: 640px) {
            :root { --gutter: 0px; }
            [data-testid="stMainBlockContainer"] { max-width: 100%; height: 100vh; border-radius: 0; border: 0; }
            [data-testid="stBottomBlockContainer"] { padding-bottom: 14px; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
    if st.session_state.get("step") in (
        "video",
        "video_stopping",
        "text",
        "scorecard",
    ):
        st.markdown("<style>:root { --card-w: 960px; }</style>", unsafe_allow_html=True)


def clear_session():
    # Return every saved value to a fresh Screen 1 state.
    account_email = st.session_state.get("authenticated_email")
    for key in list(st.session_state.keys()):
        del st.session_state[key]
    if account_email:
        st.session_state.authenticated_email = account_email
    st.session_state.step = "name"
    st.session_state.chat = [
        {
            "who": "assistant",
            "text": "Hi! What's your name?",
            "typing_pending": True,
        }
    ]
    st.session_state.minutes_left = None
    st.session_state.minutes_checked = False


def initialise_session():
    # Fill session defaults only when this browser tab is first opened.
    if "step" not in st.session_state:
        clear_session()


def show_topbar():
    # Card header: brand on the left, account chip on the right, actions in the same strip.
    account_email = st.session_state.get("authenticated_email")
    with st.container(key="cardhead"):
        st.markdown(
            f"""
            <div class="card-head">
                <div class="brand">
                    <span class="brand-mark">
                        <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
                            <path d="M7.5 7.5h9v9h-9z" stroke="white" stroke-width="1.7"/>
                            <path d="M12 3v4.5M12 16.5V21M3 12h4.5M16.5 12H21" stroke="white" stroke-width="1.7" stroke-linecap="round"/>
                            <circle cx="12" cy="12" r="2" fill="white"/>
                        </svg>
                    </span>
                    <span><strong>AI Interviewer</strong><small><i></i>PRIYA IS ONLINE</small></span>
                </div>
                <div class="chip"><span>
                    <svg viewBox="0 0 24 24" fill="none" stroke="#2563eb" stroke-width="2" stroke-linecap="round">
                        <circle cx="12" cy="8" r="4"/><path d="M4 21c1-5 4-7 8-7s7 2 8 7"/></svg></span>{account_email or "Guest demo"}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if account_email:
            _, logout = st.columns([3.9, 1])
            with logout:
                if st.button("Log out", use_container_width=True, key="topbar_logout"):
                    clear_session()
                    st.session_state.pop("authenticated_email", None)
                    st.query_params.clear()
                    st.query_params["view"] = "login"
                    st.rerun()


def show_hero():
    # Short intro line inside the card.
    st.markdown(
        '<p class="intro">Practise a role-specific interview with an AI interviewer. '
        'Choose video or text, and finish when you are ready.</p>',
        unsafe_allow_html=True,
    )


USER_ICON = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="#2563eb" stroke-width="2" stroke-linecap="round">'
    '<circle cx="12" cy="8" r="4"/><path d="M4 21c1-5 4-7 8-7s7 2 8 7"/></svg>'
)


def priya_html(body):
    # One Priya bubble: monogram avatar, name line, then the message body.
    return (
        '<div class="msg ai"><div class="av">P</div><div class="bubble">'
        '<span class="who">PRIYA · AI INTERVIEWER</span>' + body + "</div></div>"
    )


def user_html(text):
    # One user bubble on the right with the user icon.
    return (
        '<div class="msg me"><div class="av user">' + USER_ICON + "</div>"
        '<div class="bubble">' + html.escape(text) + "</div></div>"
    )


def show_priya_message(text, animate=True):
    # Show typing dots for a moment before a newly sent message.
    slot = st.empty()
    if animate:
        slot.markdown(
            priya_html('<span class="typing"><i></i><i></i><i></i></span>'),
            unsafe_allow_html=True,
        )
        time.sleep(1.4)
    slot.markdown(priya_html(html.escape(text)), unsafe_allow_html=True)


def check_free_minutes():
    # Check Beyond Presence once and keep the result for this session.
    if not st.session_state.get("minutes_checked", False):
        with st.spinner("Checking free avatar minutes..."):
            st.session_state.minutes_left = get_minutes_left()
        st.session_state.minutes_checked = True


def show_minutes():
    # Show a number, unknown, or the low-minutes warning.
    minutes = st.session_state.get("minutes_left")
    shown = int(minutes) if isinstance(minutes, (int, float)) else "unknown"
    st.markdown(
        f"""
        <div class="minutes"><svg viewBox="0 0 24 24" fill="none" stroke="#2563eb" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>
        Free avatar minutes left this month: <b>{shown}</b></div>
        """,
        unsafe_allow_html=True,
    )
    if isinstance(minutes, (int, float)) and int(minutes) < INTERVIEW_DURATION_MINUTES:
        st.warning(
            f"Fewer than {INTERVIEW_DURATION_MINUTES} free avatar minutes remain. "
            "You can still start; the provider may end the session if its usage "
            "allowance runs out."
        )
    elif minutes is None:
        st.caption(
            "The provider usage balance is unavailable. You can still start; "
            "Beyond Presence account limits still apply."
        )


@st.fragment(run_every="1s")
def show_interview_timer():
    # Keep the text deadline while showing elapsed time for the stoppable video call.
    started_at = st.session_state.get("interview_started_at")
    if not started_at:
        return
    elapsed = int(time.time() - started_at)
    if st.session_state.get("mode") == "video":
        minutes, seconds = divmod(elapsed, 60)
        st.caption(f"Elapsed time: {minutes:02d}:{seconds:02d}")
        return
    remaining = max(0, INTERVIEW_DURATION_MINUTES * 60 - elapsed)
    if remaining == 0:
        finish_text_interview()
        st.rerun()
    minutes, seconds = divmod(remaining, 60)
    question_status = ""
    if st.session_state.get("mode") == "text":
        question_count = len(st.session_state.get("questions", []))
        question_status = (
            f" · Questions: {question_count}/{MAX_INTERVIEW_QUESTIONS}"
        )
    st.caption(f"Time remaining: {minutes:02d}:{seconds:02d}{question_status}")


def show_chat():
    # Display chat history in the order it was added.
    for message in st.session_state.chat:
        if message["who"] == "assistant":
            animate = message.pop("typing_pending", False)
            show_priya_message(message["text"], animate=animate)
        elif message["who"] == "user":
            st.markdown(user_html(message["text"]), unsafe_allow_html=True)
        else:
            st.chat_message(message["who"]).write(message["text"])


def show_name_screen():
    # Collect the user's name and begin the interview.
    show_hero()
    check_free_minutes()
    show_minutes()
    show_chat()
    submitted = st.chat_input("Type your name and press Enter")
    if submitted is not None:
        if not submitted.strip():
            st.error("Please type your name so I know what to call you.")
            return
        st.session_state.name = clean_one_line(submitted, 40)
        st.session_state.chat.append({"who": "user", "text": st.session_state.name})
        st.session_state.chat.append(
            {
                "who": "assistant",
                "text": (
                    f"Nice to meet you, {st.session_state.name}! "
                    "Which role are you applying for?"
                ),
                "typing_pending": True,
            }
        )
        st.session_state.step = "role"
        st.rerun()


def show_role_screen():
    # Collect the role while keeping earlier chat messages visible.
    show_hero()
    show_minutes()
    show_chat()
    st.caption("For example: AI Engineer, Software Developer")
    submitted = st.chat_input("Type the role, for example AI Engineer")
    if submitted is not None:
        if not submitted.strip():
            st.error("Please type the role you are applying for.")
            return
        st.session_state.role = clean_one_line(submitted, 60)
        st.session_state.chat.append({"who": "user", "text": st.session_state.role})
        st.session_state.chat.append(
            {
                "who": "assistant",
                "text": "Great. Please upload your resume as a PDF.",
                "typing_pending": True,
            }
        )
        st.session_state.step = "resume"
        st.rerun()


def show_resume_screen():
    # Read the PDF and ask Groq to prepare a balanced interview question plan.
    show_hero()
    show_minutes()
    show_chat()
    uploaded = st.file_uploader(
        "Upload your resume (PDF only, up to 5 MB)",
        type=["pdf"],
    )
    if st.button("Continue", disabled=uploaded is None, key="resume_continue"):
        try:
            with st.spinner("Reading your resume..."):
                resume_text = read_resume(uploaded)
            st.session_state.resume_text = resume_text
        except Exception as error:
            st.error(str(error))
            return
        try:
            with st.spinner("Writing your interview questions..."):
                questions = make_questions(st.session_state.role, resume_text)
        except Exception as error:
            st.error(str(error))
            st.button("Try again", key="try_questions")
            return
        st.session_state.question_plan = questions
        st.session_state.questions = questions
        st.session_state.chat.append(
            {
                "who": "assistant",
                "text": (
                    f"Your interview plan is ready, {st.session_state.name}. "
                    f"We'll cover at least {MIN_INTERVIEW_QUESTIONS} questions, "
                    "with relevant follow-ups."
                ),
            }
        )
        st.session_state.chat.append(
            {
                "who": "assistant",
                "text": "How would you like to take the interview?",
                "typing_pending": True,
            }
        )
        st.session_state.step = "choose"
        st.rerun()
    st.caption(
        "Your resume text is sent to an AI service to write your questions. "
        "This app does not store it anywhere."
    )


def show_choose_screen():
    # Let the user choose the video or text interview mode.
    show_chat()
    with st.container(key="choose"):
        left, right = st.columns(2)
        with left:
            video_clicked = st.button(
                "Start video interview",
                type="primary",
                use_container_width=True,
            )
            st.caption(
                "Available free avatar minutes may limit the call. "
                "Allow your microphone when the browser asks."
            )
        with right:
            text_clicked = st.button(
                "Use text mode",
                use_container_width=True,
            )
            st.caption(
                "Answer one question at a time; follow-ups adapt to your answers."
            )
    if video_clicked:
        try:
            with st.spinner("Getting your video interviewer ready..."):
                agent_id = create_interviewer(
                    st.session_state.name,
                    st.session_state.role,
                    st.session_state.questions,
                )
        except Exception as error:
            st.error(str(error))
            return
        st.session_state.agent_id = agent_id
        st.session_state.mode = "video"
        st.session_state.questions = []
        st.session_state.answers = []
        st.session_state.interview_started_at = time.time()
        st.session_state.step = "video"
        st.rerun()
    if text_clicked:
        st.session_state.mode = "text"
        start_text_interview()
        st.session_state.step = "text"
        st.rerun()


def start_text_interview():
    # Initialize one-question-at-a-time text mode and its shared time limit.
    first_question = st.session_state.question_plan[0]
    st.session_state.questions = [first_question]
    st.session_state.answers = []
    st.session_state.current_question = first_question
    st.session_state.question_generation_error = None
    st.session_state.interview_started_at = time.time()


def build_text_conversation():
    # Convert submitted text answers and their matching questions into a transcript.
    lines = []
    for index, (question, answer) in enumerate(
        zip(st.session_state.questions, st.session_state.answers)
    ):
        lines.append(f"Question {index + 1}: {question}")
        lines.append(f"Answer {index + 1}: {answer}")
    return "\n".join(lines)


def build_text_answered_pairs():
    # Pass only submitted, non-empty answers to the scorecard generator.
    return [
        {"question": question, "answer": answer}
        for question, answer in zip(
            st.session_state.questions, st.session_state.answers
        )
        if answer.strip()
    ]


def finish_text_interview():
    # Preserve a typed current answer, then score whatever was actually provided.
    current_question = st.session_state.get("current_question")
    if current_question:
        answer_key = f"text_answer_{len(st.session_state.questions)}"
        answer = str(st.session_state.get(answer_key, "")).strip()
        if answer:
            st.session_state.answers.append(answer)
        st.session_state.current_question = None
    st.session_state.step = "scoring"


def request_next_text_question():
    # Save the next adaptive question without losing submitted answers on API errors.
    if (
        time.time() - st.session_state.interview_started_at
        >= INTERVIEW_DURATION_MINUTES * 60
    ):
        st.session_state.step = "scoring"
        return True
    try:
        question = make_next_question(
            st.session_state.role,
            st.session_state.resume_text,
            st.session_state.question_plan,
            build_text_conversation(),
            st.session_state.questions,
        )
    except Exception as error:
        st.session_state.question_generation_error = str(error)
        return False
    if (
        time.time() - st.session_state.interview_started_at
        >= INTERVIEW_DURATION_MINUTES * 60
    ):
        st.session_state.step = "scoring"
        st.session_state.current_question = None
        return True
    if question is None or len(st.session_state.questions) >= MAX_INTERVIEW_QUESTIONS:
        st.session_state.step = "scoring"
        st.session_state.current_question = None
        return True
    st.session_state.questions.append(question)
    st.session_state.current_question = question
    st.session_state.question_generation_error = None
    return True


def show_video_screen():
    # Embed the selected interviewer and offer a direct link.
    st.title(f"Your interview, {st.session_state.name}")
    show_interview_timer()
    st.write(
        "Allow your microphone when your browser asks. "
        f"The interviewer will ask {MIN_INTERVIEW_QUESTIONS}-"
        f"{MAX_INTERVIEW_QUESTIONS} questions, one at a time, with follow-ups based on "
        "your answers. Stop the interview whenever you are ready."
    )
    interview_url = f"https://bey.chat/{st.session_state.agent_id}"
    st.iframe(interview_url, height=620)
    st.link_button(
        "Video not showing? Open it in a new tab",
        interview_url,
    )
    st.caption(
        "If you open the call in a separate tab, leave the call there before "
        "selecting Stop Interview."
    )
    if st.button("Stop Interview", type="primary"):
        st.session_state.video_stop_requested_at = time.time()
        st.session_state.step = "video_stopping"
        st.rerun()


@st.fragment(run_every="1s")
def finish_video_stop_after_disconnect():
    # Let the removed iframe disconnect before requesting the final transcript.
    stopped_at = st.session_state.get("video_stop_requested_at")
    if stopped_at and time.time() - stopped_at >= 2:
        st.session_state.step = "scoring"
        st.rerun()
    st.caption("Disconnecting the avatar call and preparing your scorecard...")


def show_video_stopping_screen():
    st.title("Ending your interview")
    finish_video_stop_after_disconnect()


def show_text_screen():
    # Collect one answer at a time and generate each following question adaptively.
    st.title(f"Text interview for {st.session_state.role}")
    show_interview_timer()
    st.write(
        f"Answer one question at a time. The interviewer will ask up to "
        f"{MAX_INTERVIEW_QUESTIONS}, including relevant follow-ups."
    )
    for index, (question, answer) in enumerate(
        zip(st.session_state.questions, st.session_state.answers)
    ):
        st.markdown(f"**Question {index + 1}: {html.escape(question)}**")
        st.markdown(user_html(answer), unsafe_allow_html=True)
    current_question = st.session_state.get("current_question")
    if not current_question:
        error = st.session_state.get("question_generation_error")
        if error:
            st.error(error)
        if st.button("Try next question", type="primary", key="retry_next_question"):
            if request_next_text_question():
                st.rerun()
            st.error(st.session_state.question_generation_error)
        if st.button("Finish interview and get my scorecard", key="finish_text_retry"):
            finish_text_interview()
            st.rerun()
        return

    question_number = len(st.session_state.questions)
    st.markdown(
        f"**Question {question_number} of up to {MAX_INTERVIEW_QUESTIONS}: "
        f"{html.escape(current_question)}**"
    )
    answer = st.text_area(
        "Your answer",
        height=150,
        placeholder="Type your answer here",
        label_visibility="collapsed",
        key=f"text_answer_{question_number}",
    )
    submit_column, finish_column = st.columns(2)
    with submit_column:
        submit_answer = st.button("Submit answer", type="primary")
    with finish_column:
        finish_interview = st.button(
            "Finish interview and get my scorecard", key="finish_text_interview"
        )
    if finish_interview:
        finish_text_interview()
        st.rerun()
    if submit_answer:
        if not answer.strip():
            st.error("Please answer the current question before continuing.")
            return
        st.session_state.answers.append(answer.strip())
        st.session_state.current_question = None
        if (
            len(st.session_state.questions) >= MAX_INTERVIEW_QUESTIONS
            or time.time() - st.session_state.interview_started_at
            >= INTERVIEW_DURATION_MINUTES * 60
        ):
            st.session_state.step = "scoring"
            st.rerun()
        if request_next_text_question():
            st.rerun()
        st.error(st.session_state.question_generation_error)


def extract_video_interview(conversation):
    # Pair candidate transcript entries with the avatar question immediately before them.
    questions = []
    answered_pairs = []
    pending_question = None
    for line in conversation.splitlines():
        if line.startswith("Interviewer:"):
            message = line.partition(":")[2].strip()
            message_lower = message.casefold()
            if message_lower.startswith("thank you"):
                message = message.split(".", 1)[-1].strip()
            elif message_lower.startswith("no problem, let's move on"):
                message = message.split(".", 1)[-1].strip()
            question_parts = [part.strip() for part in message.split("?")[:-1]]
            if not question_parts and _looks_like_interview_question(message):
                question_parts = [message.strip()]
            for question in question_parts:
                if question:
                    pending_question = question + "?"
                    questions.append(pending_question)
        elif line.startswith("Candidate:"):
            answer = line.partition(":")[2].strip()
            if pending_question and answer:
                answered_pairs.append(
                    {"question": pending_question, "answer": answer}
                )
                pending_question = None
    return questions[:MAX_INTERVIEW_QUESTIONS], answered_pairs[:MAX_INTERVIEW_QUESTIONS]


def _looks_like_interview_question(message):
    question_starts = (
        "what ",
        "how ",
        "why ",
        "when ",
        "where ",
        "which ",
        "who ",
        "can you ",
        "could you ",
        "would you ",
        "tell me ",
        "describe ",
        "explain ",
        "walk me ",
        "share ",
        "give me ",
        "talk about ",
        "let's discuss ",
        "let's explore ",
        "let's consider ",
    )
    return message.casefold().startswith(question_starts)


def show_scoring_screen():
    # Generate one scorecard for the actual answers, regardless of completion.
    if "result" in st.session_state:
        st.session_state.step = "scorecard"
        st.rerun()

    answered_pairs = []
    if st.session_state.mode == "video":
        try:
            conversation = st.session_state.get("conversation_text")
            if not conversation:
                with st.spinner("Collecting what was said in your interview..."):
                    conversation = get_conversation_text(st.session_state.agent_id)
                st.session_state.conversation_text = conversation
        except Exception as error:
            if "I didn't hear any answers" in str(error):
                conversation = ""
            else:
                st.error(str(error))
                left, right = st.columns(2)
                with left:
                    if st.button("Try again"):
                        st.rerun()
                with right:
                    if st.button("Use text mode"):
                        st.session_state.mode = "text"
                        start_text_interview()
                        st.session_state.step = "text"
                        st.rerun()
                return
        video_questions, answered_pairs = extract_video_interview(conversation)
        st.session_state.questions = video_questions
    else:
        answered_pairs = build_text_answered_pairs()

    try:
        with st.spinner("Scoring your answers..."):
            result = score_interview(
                st.session_state.role,
                st.session_state.resume_text,
                st.session_state.questions,
                answered_pairs,
            )
    except Exception as error:
        st.error(str(error))
        if st.button("Try again", key="try_scoring"):
            st.rerun()
        return
    st.session_state.result = result
    st.session_state.step = "scorecard"
    st.rerun()


def show_scorecard_screen():
    # Display the saved scorecard and offer a fresh interview.
    st.title("Your interview scorecard")
    st.write(f"{st.session_state.name} · {st.session_state.role}")
    result = st.session_state.result
    left, right = st.columns(2)
    overall_score = result.get("overall_score", result.get("interview_score"))
    with left:
        score_text = f"{overall_score} / 100" if overall_score is not None else "N/A"
        st.metric("Overall score", score_text)
    with right:
        resume_fit = result.get("resume_fit_percent")
        resume_fit_text = f"{resume_fit}%" if resume_fit is not None else "Not assessed"
        st.metric("Resume fit for this role", resume_fit_text)
    asked, answered, unanswered = st.columns(3)
    asked.metric("Questions asked", result.get("questions_asked", 0))
    answered.metric("Questions answered", result.get("questions_answered", 0))
    unanswered.metric("Unanswered", result.get("questions_unanswered", 0))
    st.subheader("Category scores")
    category_labels = {
        "technical_knowledge": "Technical knowledge",
        "accuracy": "Accuracy",
        "communication": "Communication and clarity",
        "problem_solving": "Problem-solving",
        "relevance": "Relevance",
        "confidence_clarity": "Confidence",
    }
    categories = result.get("category_scores", {})
    category_columns = st.columns(3)
    for index, (category, label) in enumerate(category_labels.items()):
        value = categories.get(category)
        shown = f"{value} / 100" if value is not None else "Not assessed"
        category_columns[index % 3].metric(label, shown)
    if result.get("insufficient_data"):
        st.info(result.get("final_summary", "Insufficient response data to evaluate."))
        st.write(result.get("detailed_feedback", ""))
        if st.button("Start a new interview", type="primary"):
            clear_session()
            st.rerun()
        return

    st.subheader("Strengths")
    for strength in result.get("strengths", []):
        st.write(f"- {strength}")
    st.subheader("Areas for improvement")
    for improvement in result.get("areas_for_improvement", []):
        st.write(f"- {improvement}")
    st.subheader("Detailed feedback")
    st.write(result.get("detailed_feedback", ""))
    st.subheader("Final summary")
    st.write(result.get("final_summary", ""))
    st.subheader("How you did, question by question")
    for index, answer in enumerate(result["answers"]):
        title = f"Q{index + 1}: {answer['question']}  ·  {answer['score']}/10"
        with st.expander(title):
            st.write(answer["summary"])
            st.write(answer.get("detailed_feedback", ""))
            for strength in answer.get("strengths", []):
                st.write(f"Strength: {strength}")
            for improvement in answer.get("improvements", []):
                st.write(f"Improvement: {improvement}")
    st.subheader("Skills missing from your resume")
    for skill in result["missing_skills"]:
        st.write(f"- {skill}")
    st.subheader("One project to add to your resume")
    st.info(result["project_idea"])
    if st.button("Start a new interview", type="primary"):
        clear_session()
        st.rerun()


initialise_session()
apply_dashboard_styles()
show_topbar()

if st.session_state.step == "name":
    show_name_screen()
elif st.session_state.step == "role":
    show_role_screen()
elif st.session_state.step == "resume":
    show_resume_screen()
elif st.session_state.step == "choose":
    show_choose_screen()
elif st.session_state.step == "video":
    show_video_screen()
elif st.session_state.step == "video_stopping":
    show_video_stopping_screen()
elif st.session_state.step == "text":
    show_text_screen()
elif st.session_state.step == "scoring":
    show_scoring_screen()
elif st.session_state.step == "scorecard":
    show_scorecard_screen()
