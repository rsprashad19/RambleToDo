import html
import json
from typing import Any
import streamlit as st
import streamlit.components.v1 as components

from sarvam_service import plan_actions, break_down_task, transcribe_audio, synthesize_nudge
import auth_db

st.set_page_config(
    page_title="RambleToDo · Sarvam AI",
    page_icon="⚡",
    layout="centered",
    initial_sidebar_state="collapsed",
)

@st.cache_resource
def _bootstrap_db() -> bool:
    auth_db.init_db()
    return True


_bootstrap_db()

# ---------- Futuristic Glassmorphic Styling ----------
st.markdown(
    """
<style>
:root {
  color-scheme: dark;
  --bg: #070B14;
  --surface: rgba(15, 23, 42, 0.72);
  --surface-strong: rgba(15, 23, 42, 0.90);
  --border: rgba(56, 189, 248, 0.22);
  --cyan: #00F0FF;
  --violet: #A78BFA;
  --text: #E2E8F0;
  --muted: #94A3B8;
  --ok: #34D399;
}

.stApp {
  background:
    radial-gradient(circle at 12% 10%, rgba(0, 240, 255, 0.12), transparent 34%),
    radial-gradient(circle at 88% 18%, rgba(167, 139, 250, 0.14), transparent 36%),
    linear-gradient(rgba(148, 163, 184, 0.04) 1px, transparent 1px),
    linear-gradient(90deg, rgba(148, 163, 184, 0.04) 1px, transparent 1px),
    var(--bg);
  background-size: auto, auto, 34px 34px, 34px 34px, auto;
  color: var(--text);
}

.hero-wrap {
  padding: 1.4rem 1.5rem 1.2rem;
  border-radius: 18px;
  background: var(--surface);
  border: 1px solid var(--border);
  backdrop-filter: blur(12px);
  box-shadow: 0 0 40px rgba(0, 240, 255, 0.08);
  margin-bottom: 1rem;
}

.hero-kicker {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  font-size: 0.75rem;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--cyan);
  margin-bottom: 0.5rem;
}

.pulse-dot {
  width: 8px;
  height: 8px;
  border-radius: 999px;
  background: var(--ok);
  box-shadow: 0 0 10px var(--ok);
  animation: pulse 2s ease-in-out infinite;
}

@keyframes pulse {
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.45; transform: scale(0.85); }
}

@media (prefers-reduced-motion: reduce) {
  .pulse-dot { animation: none; }
}

.hero-title {
  margin: 0;
  font-size: 2rem;
  font-weight: 800;
  letter-spacing: -0.02em;
  background: linear-gradient(90deg, #F8FAFC 0%, #67E8F9 55%, #C4B5FD 100%);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
}

.hero-sub {
  margin: 0.45rem 0 0.9rem;
  color: var(--muted);
  font-size: 0.96rem;
}

.chip-row {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.model-chip {
  font-size: 0.75rem;
  padding: 0.25rem 0.65rem;
  border-radius: 999px;
  border: 1px solid rgba(148, 163, 184, 0.24);
  background: rgba(2, 6, 23, 0.55);
  color: #CBD5E1;
}

.model-chip.active {
  border-color: rgba(0, 240, 255, 0.45);
  color: #67E8F9;
}

.glass-card {
  padding: 1.1rem 1.25rem;
  border-radius: 14px;
  background: var(--surface);
  border: 1px solid var(--border);
  backdrop-filter: blur(10px);
  margin: 0.75rem 0;
}

.priority-card {
  padding: 1.3rem 1.35rem;
  border-radius: 16px;
  background: linear-gradient(135deg, rgba(0, 240, 255, 0.10), rgba(167, 139, 250, 0.10)), var(--surface-strong);
  border: 1px solid rgba(0, 240, 255, 0.55);
  box-shadow: 0 0 28px rgba(0, 240, 255, 0.14);
  margin: 0.9rem 0;
}

.card-label {
  font-size: 0.72rem;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--cyan);
  font-weight: 700;
  margin-bottom: 0.35rem;
}

.card-label.violet { color: var(--violet); }

.priority-title {
  font-size: 1.32rem;
  font-weight: 700;
  color: #F8FAFC;
  margin: 0.15rem 0 0.65rem;
}

.step-box {
  padding: 0.75rem 0.95rem;
  border-radius: 10px;
  background: rgba(2, 6, 23, 0.62);
  border-left: 3px solid var(--cyan);
  color: #E2E8F0;
  font-size: 0.96rem;
}

.transcript-box {
  border-left: 3px solid var(--violet);
  color: #CBD5E1;
  font-style: italic;
}

.nudge-box {
  border: 1px dashed rgba(167, 139, 250, 0.45);
  background: rgba(15, 23, 42, 0.55);
  color: #DDD6FE;
  border-radius: 12px;
  padding: 0.85rem 1rem;
  margin-top: 0.8rem;
}

.meta-row {
  display: flex;
  flex-wrap: wrap;
  gap: 0.45rem;
  margin-bottom: 0.55rem;
}

.badge {
  font-size: 0.72rem;
  font-weight: 700;
  padding: 0.18rem 0.55rem;
  border-radius: 999px;
  border: 1px solid rgba(148, 163, 184, 0.3);
  background: rgba(2, 6, 23, 0.65);
  color: #CBD5E1;
}

.badge-easy { border-color: rgba(52, 211, 153, 0.5); color: #6EE7B7; }
.badge-medium { border-color: rgba(251, 191, 36, 0.5); color: #FDE68A; }
.badge-hard { border-color: rgba(248, 113, 113, 0.5); color: #FCA5A5; }

.context-text {
  color: #CBD5E1;
  font-size: 0.90rem;
  margin: 0.35rem 0 0.7rem;
  line-height: 1.45;
}

div.stButton > button[kind="primary"] {
  background: linear-gradient(90deg, #00D2FF 0%, #7C3AED 100%);
  color: #FFFFFF;
  border: 0;
  border-radius: 12px;
  font-weight: 700;
  padding: 0.65rem 1.2rem;
  box-shadow: 0 0 22px rgba(0, 210, 255, 0.25);
  transition: transform 0.15s ease, box-shadow 0.15s ease;
}

div.stButton > button[kind="primary"]:hover {
  transform: translateY(-1px);
  box-shadow: 0 0 30px rgba(0, 210, 255, 0.42);
}

#MainMenu, footer { visibility: hidden; }
</style>
""",
    unsafe_allow_html=True,
)


# ---------- Helper: Normalize JSON from sarvam_service.py ----------
def _normalize_task(item: Any, fallback_title: str) -> dict:
    if not isinstance(item, dict):
        item = {"title": str(item or fallback_title)}

    diff = str(item.get("difficulty") or "Medium").strip().capitalize()
    if diff not in {"Easy", "Medium", "Hard"}:
        diff = "Medium"

    try:
        est_mins = max(1, int(item.get("estimated_minutes") or 15))
    except (TypeError, ValueError):
        est_mins = 15

    first_step = str(
        item.get("first_5_min_step")
        or item.get("five_minute_step")
        or item.get("first_minute_step")
        or item.get("first_step")
        or item.get("starter_step")
        or "Set a 5-minute timer and do just the first tiny action."
    ).strip()

    raw_steps = item.get("sub_steps") or []
    if isinstance(raw_steps, str):
        raw_steps = [raw_steps]
    elif not isinstance(raw_steps, list):
        raw_steps = []
    sub_steps = [str(s).strip() for s in raw_steps if str(s).strip()]
    if not sub_steps:
        sub_steps = [first_step]

    return {
        "title": str(item.get("title") or item.get("task") or fallback_title).strip(),
        "difficulty": diff,
        "estimated_minutes": est_mins,
        "context": str(item.get("context") or item.get("why_first") or item.get("reason") or "").strip(),
        "first_5_min_step": first_step,
        "sub_steps": sub_steps,
        "completion_tip": str(
            item.get("completion_tip")
            or item.get("quick_win_nudge")
            or "Momentum unlocked—keep rolling!"
        ).strip(),
        "version": 0,
    }


def normalize_plan(raw) -> dict:
    """Accept a dict or JSON string and map common field names cleanly."""
    if isinstance(raw, str):
        cleaned = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        raw = json.loads(cleaned)

    if not isinstance(raw, dict):
        raise ValueError("Expected a structured JSON object from Sarvam 105B.")

    top = (
        raw.get("priority_task")
        or raw.get("top_task")
        or raw.get("primary_task")
        or raw.get("number_one_task")
    )
    priority_task = _normalize_task(top, "Start your smallest high-impact task")

    remaining_raw = (
        raw["remaining_tasks"]
        if "remaining_tasks" in raw
        else (raw.get("other_tasks") or raw.get("tasks") or [])
    )
    if not isinstance(remaining_raw, list):
        remaining_raw = []
    remaining = [
        _normalize_task(item, f"Task {idx + 1}")
        for idx, item in enumerate(remaining_raw)
    ]

    nudge = (
        raw.get("nudge_line")
        or raw.get("nudge")
        or raw.get("motivational_nudge")
        or raw.get("encouragement")
        or "Momentum beats perfection. Just win the next 5 minutes."
    )

    return {
        "priority_task": priority_task,
        "remaining": remaining,
        "nudge": str(nudge),
    }

def render_focus_timer(seconds: int = 300) -> None:
    """Client-side 5-minute focus timer (zero Streamlit reruns / zero API calls)."""
    components.html(
        f"""
        <div style="font-family: system-ui, sans-serif; display:flex; align-items:center; justify-content:space-between;
                    gap:12px; padding:12px 16px; border-radius:12px;
                    background:rgba(2,6,23,0.72); border:1px solid rgba(0,240,255,0.28); color:#E2E8F0;">
          <div>
            <div style="font-size:11px; letter-spacing:0.12em; text-transform:uppercase; color:#67E8F9;">
              5-Minute Ignition Timer
            </div>
            <div id="clock" style="font-size:26px; font-weight:800; font-variant-numeric:tabular-nums;">05:00</div>
          </div>
          <div style="display:flex; gap:8px;">
            <button onclick="toggleTimer()" id="toggleBtn"
                    style="cursor:pointer; border:0; border-radius:8px; padding:8px 14px; font-weight:700;
                           background:linear-gradient(90deg,#00D2FF,#7C3AED); color:#fff;">
              Start
            </button>
            <button onclick="resetTimer()"
                    style="cursor:pointer; border:1px solid rgba(148,163,184,0.35); border-radius:8px;
                           padding:8px 12px; font-weight:600; background:transparent; color:#CBD5E1;">
              Reset
            </button>
          </div>
        </div>
        <script>
          let remaining = {seconds};
          let interval = null;
          function fmt(s) {{
            const m = String(Math.floor(s / 60)).padStart(2, '0');
            const sec = String(s % 60).padStart(2, '0');
            return `${{m}}:${{sec}}`;
          }}
          function toggleTimer() {{
            const btn = document.getElementById('toggleBtn');
            if (interval) {{
              clearInterval(interval);
              interval = null;
              btn.textContent = 'Resume';
              return;
            }}
            btn.textContent = 'Pause';
            interval = setInterval(() => {{
              if (remaining <= 0) {{
                clearInterval(interval);
                interval = null;
                document.getElementById('clock').textContent = 'DONE ⚡';
                btn.textContent = 'Start';
                return;
              }}
              remaining -= 1;
              document.getElementById('clock').textContent = fmt(remaining);
            }}, 1000);
          }}
          function resetTimer() {{
            clearInterval(interval);
            interval = null;
            remaining = {seconds};
            document.getElementById('clock').textContent = fmt(remaining);
            document.getElementById('toggleBtn').textContent = 'Start';
          }}
        </script>
        """,
        height=82,
    )


# ---------- Session State ----------
st.session_state.setdefault("transcript", None)
st.session_state.setdefault("plan", None)
st.session_state.setdefault("plan_id", 0)
st.session_state.setdefault("error_msg", None)
st.session_state.setdefault("nudge_audio", None)
st.session_state.setdefault("celebrated_tasks", set())
st.session_state.setdefault("celebrated_all", False)
st.session_state.setdefault("user", None)
st.session_state.setdefault("auth_mode", None)  # None | "local" | "google" | "guest"
st.session_state.setdefault("db_plan_id", None)
st.session_state.setdefault("task_rows", [])
st.session_state.setdefault("load_seq", 0)


# ---------- Header ----------
st.markdown(
    """
<div class="hero-wrap">
  <div class="hero-kicker"><span class="pulse-dot"></span> Resolution 05 · Neural Task Agent</div>
  <h1 class="hero-title">RambleToDo</h1>
  <p class="hero-sub">Speak a messy 30-second dump (or type it) and get your <strong>#1 task + 5-minute starter step</strong>—powered by Sarvam AI.</p>
  <div class="chip-row">
    <span class="model-chip active">● saaras:v4 · Voice STT</span>
    <span class="model-chip active">● sarvam-105b · Action Planner</span>
    <span class="model-chip active">● bulbul:v4-flash · Voice Nudge</span>
  </div>
</div>
""",
    unsafe_allow_html=True,
)

def _google_oauth_configured() -> bool:
    try:
        auth = st.secrets.get("auth", {})
        cfg = auth["google"] if "google" in auth else auth
        cid = str(cfg.get("client_id", ""))
        csec = str(cfg.get("client_secret", ""))
        return bool(
            cid and csec
            and not cid.startswith("YOUR_GOOGLE_")
            and not csec.startswith("YOUR_GOOGLE_")
        )
    except Exception:
        return False


def _clear_active_plan() -> None:
    st.session_state.transcript = None
    st.session_state.plan = None
    st.session_state.db_plan_id = None
    st.session_state.task_rows = []
    st.session_state.nudge_audio = None
    st.session_state.celebrated_tasks = set()
    st.session_state.celebrated_all = False


# Sync Streamlit native Google OIDC login if active
if st.session_state.auth_mode is None and _google_oauth_configured():
    try:
        email = getattr(st.user, "email", "") or ""
        if getattr(st.user, "is_logged_in", False) and email:
          st.session_state.user = auth_db.upsert_google_user(
              getattr(st.user, "name", "") or "",
              email,
          )
          st.session_state.auth_mode = "google"
    except Exception:
        pass

# ---------- Auth Gate (with 1-Click Guest Demo Mode) ----------
if st.session_state.auth_mode is None:
    st.markdown(
        '<div class="glass-card">'
        '<div class="card-label">Sign in to save your focus history</div>'
        '<div style="color:#94A3B8; font-size:0.88rem;">'
        'Create an account to keep your tasks across refreshes, or jump straight into Guest Demo Mode.</div>'
        '</div>',
        unsafe_allow_html=True,
    )
    tab_login, tab_signup = st.tabs(["🔑 Log In", "✨ Create Account"])

    with tab_login:
        with st.form("login_form"):
            login_email = st.text_input("Email")
            login_pw = st.text_input("Password", type="password")
            login_submitted = st.form_submit_button("Log In", type="primary", use_container_width=True)
        if login_submitted:
            user, err = auth_db.authenticate_local_user(login_email, login_pw)
            if err:
                st.error(err)
            else:
                st.session_state.user = user
                st.session_state.auth_mode = "local"
                st.rerun()

    with tab_signup:
        with st.form("signup_form"):
            reg_name = st.text_input("Name")
            reg_email = st.text_input("Email")
            reg_pw = st.text_input("Password (min 8 chars)", type="password")
            reg_submitted = st.form_submit_button("Create Account", type="primary", use_container_width=True)
        if reg_submitted:
            try:
                user = auth_db.create_local_user(reg_name, reg_email, reg_pw)
                st.session_state.user = user
                st.session_state.auth_mode = "local"
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))

    col_google, col_guest = st.columns(2)
    with col_google:
        if _google_oauth_configured():
            if st.button("Continue with Google", use_container_width=True):
                provider = "google" if "google" in st.secrets.get("auth", {}) else None
                st.login(provider) if provider else st.login()
        else:
            st.button(
                "Continue with Google (setup pending)",
                disabled=True,
                use_container_width=True,
                help="Configure [auth] in .streamlit/secrets.toml to enable Google OAuth.",
            )
    with col_guest:
        if st.button("🚀 Continue as Guest (Demo)", use_container_width=True):
            st.session_state.user = None
            st.session_state.auth_mode = "guest"
            st.rerun()

    st.stop()

# ---------- Sidebar: Account & Saved History ----------
active_user = st.session_state.user
with st.sidebar:
    if active_user:
        st.markdown(f"**Signed in as {active_user['name']}**")
        st.caption(f"{active_user['email']} · {active_user['auth_provider']}")
        if st.button("Sign Out", use_container_width=True):
            was_google = st.session_state.auth_mode == "google"
            st.session_state.user = None
            st.session_state.auth_mode = None
            _clear_active_plan()
            if was_google:
                st.logout()
            st.rerun()

        st.divider()
        st.subheader("Saved History")
        history = auth_db.get_user_plans(active_user["id"], limit=15)
        if not history:
            st.caption("No saved action plans yet.")
        for item in history:
            title = item["top_task_title"] or "Untitled plan"
            label = f"{title[:28]} ({item['completed_tasks']}/{item['total_tasks']})"
            if st.button(label, key=f"load_plan_{item['id']}", use_container_width=True):
                loaded = auth_db.get_plan_with_tasks(item["id"], active_user["id"])
                if loaded:
                    st.session_state.db_plan_id = loaded["id"]
                    st.session_state.load_seq += 1
                    st.session_state.plan = normalize_plan(loaded["plan"])
                    st.session_state.transcript = loaded["transcript"]
                    st.session_state.task_rows = loaded["tasks"]
                    st.session_state.nudge_audio = None
                    st.session_state.celebrated_all = False
                    st.session_state.celebrated_tasks = {
                        "top" if t["task_index"] == 0 else f"rem_{t['task_index'] - 1}"
                        for t in loaded["tasks"]
                        if t["is_completed"]
                    }
                    st.rerun()
        st.divider()
        st.subheader("Completed Tasks")
        completed = auth_db.get_completed_tasks(active_user["id"], limit=20)
        if not completed:
            st.caption("Complete all sub-steps on a task to log your wins here.")
        for task in completed:
            done_date = (task["completed_at"] or "")[:10]
            st.markdown(
                f"✅ **{task['title']}**  \n"
                f"`{task['difficulty']}` · ~{task['estimated_minutes']}m · {done_date}"
            )
    else:
        st.markdown("**Guest Demo Mode**")
        st.caption("Plans are kept in this session only.")
        if st.button("Sign In / Create Account", use_container_width=True):
            st.session_state.auth_mode = None
            _clear_active_plan()
            st.rerun()

# ---------- Input Studio ----------
tab_voice, tab_text = st.tabs(["🎙️ Voice Dump (max 30s)", "⌨️ Type / Paste"])

audio_file = None
typed_text = ""

with tab_voice:
    st.caption("Keep recordings **under 30 seconds** (REST API limit · ~₹0.25 per 30s clip). English, Hindi, Tamil, Hinglish & Tanglish supported.")
    audio_file = st.audio_input("Record your brain dump (max 30 sec)")

with tab_text:
    typed_text = st.text_area(
        "Dump everything on your mind",
        placeholder="e.g., Need to reply to my professor, finish slides for Friday, pay Wi-Fi bill, and stop putting off my resume update...",
        height=130,
    )

col_mode, col_tip = st.columns([2, 1.3])
with col_mode:
    stt_mode = st.segmented_control(
        "Transcription Mode (Saaras v4)",
        options=["codemix", "transcribe", "translate"],
        default="codemix",
        help="Use 'codemix' for Tanglish/Hinglish, 'transcribe' for native script, or 'translate' for English output.",
    )
    stt_mode = stt_mode or "codemix"

with col_tip:
    st.markdown(
        '<div class="glass-card" style="padding:0.55rem 0.8rem; margin-top:1.45rem; font-size:0.78rem; color:#94A3B8;">'
        '🛡️ Credits safe: API runs <strong>only</strong> when you click the button below.</div>',
        unsafe_allow_html=True,
    )
col_energy, col_friction = st.columns([1.3, 1])

with col_energy:
    energy_level = st.segmented_control(
        "Current Energy",
        options=["Low energy", "Steady", "Deep focus"],
        default="Steady",
        key="energy_level_input",
    )
    energy_level = energy_level or "Steady"

with col_friction:
    friction_tag = st.selectbox(
        "Stuck? Why am I avoiding this?",
        options=["None", "Unclear", "Too big", "Boring", "Tired"],
        key="friction_tag_input",
    )

run_clicked = st.button("⚡ Build My Action Plan", type="primary", use_container_width=True)


# ---------- Explicit API Execution ----------
if run_clicked:
    st.session_state.error_msg = None
    has_audio = audio_file is not None
    has_text = bool(typed_text and typed_text.strip())

    if not has_audio and not has_text:
        st.warning("Record a short voice dump or type a few tasks first.")
    else:
        try:
            with st.status("Initializing Sarvam AI pipeline...", expanded=True) as status:
                if has_audio:
                    st.write("🎧 Listening & transcribing with **Saaras v4** (`" + stt_mode + "`)...")
                    transcript = transcribe_audio(audio_file.getvalue(), mode=stt_mode)
                    if not transcript or not str(transcript).strip():
                        raise ValueError("No speech detected. Please speak clearly and stay under 30 seconds.")
                    brain_dump = str(transcript).strip()
                    st.session_state.transcript = brain_dump
                else:
                    brain_dump = typed_text.strip()
                    st.session_state.transcript = None

                st.write("🧠 Prioritizing tasks & crafting 5-minute step with **Sarvam 105B**...")
                raw_plan = plan_actions(
                    brain_dump,
                    energy_level=energy_level,
                    friction_tag=friction_tag,
                )
                normalized = normalize_plan(raw_plan)
                st.session_state.plan = normalized
                st.session_state.nudge_audio = None
                st.session_state.celebrated_tasks = set()
                st.session_state.celebrated_all = False

                if st.session_state.user:
                    db_plan_id = auth_db.save_plan(
                        st.session_state.user["id"],
                        brain_dump,  # non-empty for both voice and typed input
                        normalized,
                    )
                    loaded = auth_db.get_plan_with_tasks(db_plan_id, st.session_state.user["id"])
                    st.session_state.db_plan_id = db_plan_id
                    st.session_state.task_rows = loaded["tasks"] if loaded else []
                else:
                    st.session_state.db_plan_id = None
                    st.session_state.task_rows = []
                    st.session_state.plan_id += 1
                status.update(label="Action plan locked in!", state="complete", expanded=False)

        except Exception as exc:
            st.session_state.error_msg = str(exc)
            st.error(
                "Could not generate your action plan. "
                "If you used voice, check that the recording is **under 30 seconds**, "
                "and verify `SARVAM_API_KEY` is set in your local `.env`."
            )
            with st.expander("Technical details"):
                st.code(str(exc))


# ---------- Results Dashboard (Cached in session_state) ----------
plan = st.session_state.plan
if plan:
    pid = (
        f"db_{st.session_state.db_plan_id}_{st.session_state.load_seq}"
        if st.session_state.db_plan_id is not None
        else f"guest_{st.session_state.plan_id}"
    )

    if st.session_state.transcript:
        safe_tx = html.escape(st.session_state.transcript)
        st.markdown(
            f'<div class="glass-card transcript-box">'
            f'<div class="card-label violet">Transcript · Saaras v4</div>'
            f'<div>“{safe_tx}”</div></div>',
            unsafe_allow_html=True,
        )

    top_task = plan["priority_task"]
    diff_cls = f"badge-{top_task['difficulty'].lower()}"
    safe_top = html.escape(top_task["title"])
    safe_step = html.escape(top_task["first_5_min_step"])
    safe_ctx = (
        f'<div class="context-text">{html.escape(top_task["context"])}</div>'
        if top_task["context"]
        else ""
    )

    st.markdown(
        f'<div class="priority-card">'
        f'<div class="card-label">🎯 #1 Task to Start RIGHT NOW</div>'
        f'<div class="priority-title">{safe_top}</div>'
        f'<div class="meta-row">'
        f'<span class="badge {diff_cls}">{html.escape(top_task["difficulty"])}</span>'
        f'<span class="badge">⏱️ ~{top_task["estimated_minutes"]} min</span>'
        f'</div>'
        f'{safe_ctx}'
        f'<div class="step-box"><strong>First 5-minute step:</strong> {safe_step}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    render_focus_timer(300)

    total_steps = 0
    completed_steps = 0
    active_friction = st.session_state.get("friction_tag_input", "None")

    task_rows_by_idx = {row["task_index"]: row for row in st.session_state.task_rows}

    def _render_task_controls(task: dict, task_key: str, task_index: int) -> tuple[int, int]:
        steps = task["sub_steps"]
        ver = task.get("version", 0)
        task_row = task_rows_by_idx.get(task_index)
        saved_state = (
            list(task_row["substeps_state"])
            if task_row and len(task_row.get("substeps_state", [])) == len(steps)
            else [False] * len(steps)
        )

        new_state: list[bool] = []
        for s_idx, step_text in enumerate(steps):
            checked = st.checkbox(
                step_text,
                value=saved_state[s_idx],
                key=f"step_{pid}_{task_key}_v{ver}_{s_idx}",
            )
            new_state.append(checked)

        checked_count = sum(1 for v in new_state if v)

        if task_row and active_user and new_state != saved_state:
            now_completed = len(new_state) > 0 and all(new_state)
            task_row["substeps_state"] = new_state
            task_row["is_completed"] = now_completed
            auth_db.update_task_progress(task_row["id"], active_user["id"], new_state, now_completed)

        if steps and checked_count == len(steps) and task_key not in st.session_state.celebrated_tasks:
            st.session_state.celebrated_tasks.add(task_key)
            st.toast(f"✅ {task['title']} — {task['completion_tip']}")

        col_tip, col_break = st.columns([1.6, 1])
        with col_tip:
            st.caption(f"💡 {task['completion_tip']}")
        with col_break:
            if st.button("🔨 Break down further", key=f"break_{pid}_{task_key}", use_container_width=True):
                with st.spinner("Splitting into 2-minute micro-steps..."):
                    try:
                        new_steps = break_down_task(
                            task["title"],
                            context=task["context"],
                            friction_tag=active_friction,
                        )
                        task["sub_steps"] = new_steps
                        task["version"] = ver + 1
                        if active_user and st.session_state.db_plan_id is not None:
                            auth_db.update_task_substeps_definition(
                                st.session_state.db_plan_id,
                                active_user["id"],
                                task_index,
                                st.session_state.plan,
                                len(new_steps),
                            )
                            if task_row:
                                task_row["substeps_state"] = [False] * len(new_steps)
                                task_row["is_completed"] = False
                        st.session_state.celebrated_tasks.discard(task_key)
                        st.session_state.celebrated_all = False
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Could not break down task: {exc}")
        return len(steps), checked_count
    
    st.markdown("**Action Steps**")
    t_s, c_s = _render_task_controls(top_task, "top", 0)
    total_steps += t_s
    completed_steps += c_s

    if plan["remaining"]:
        rem_mins = sum(item["estimated_minutes"] for item in plan["remaining"])
        st.markdown(f"#### 🗂️ Up Next ({len(plan['remaining'])} tasks · ~{rem_mins}m total)")
        for idx, item in enumerate(plan["remaining"]):
            exp_label = f"{item['title']} · {item['difficulty']} · ~{item['estimated_minutes']}m"
            with st.expander(exp_label, expanded=False):
                if item["context"]:
                    st.write(item["context"])
                st.info(f"**First 5-minute step:** {item['first_5_min_step']}")
                t_s, c_s = _render_task_controls(item, f"rem_{idx}", idx + 1)
                total_steps += t_s
                completed_steps += c_s

    safe_total = max(total_steps, 1)
    st.progress(
        completed_steps / safe_total,
        text=f"Momentum: {completed_steps}/{total_steps} sub-steps completed",
    )
    if total_steps > 0 and completed_steps == total_steps and not st.session_state.celebrated_all:
        st.session_state.celebrated_all = True
        st.balloons()
        st.toast("All tasks cleared! Great focus streak ⚡")

    safe_nudge = html.escape(plan["nudge"])
    st.markdown(
        f'<div class="nudge-box">'
        f'<div class="card-label violet">Voice Nudge · bulbul:v4-flash</div>'
        f'<div>“{safe_nudge}”</div></div>',
        unsafe_allow_html=True,
    )

    VOICE_OPTIONS = {
        "English (en-IN)": ("en-IN", "simran_en_customer"),
        "Hindi (hi-IN)": ("hi-IN", "kavya_hi_conversational"),
    }
    col_voice, col_play = st.columns([1.4, 1])
    with col_voice:
        voice_choice = st.selectbox(
            "Voice",
            options=list(VOICE_OPTIONS.keys()),
            key=f"nudge_voice_{pid}",
            label_visibility="collapsed",
        )
    with col_play:
        play_clicked = st.button("🔊 Play Voice Nudge", key=f"play_nudge_{pid}", use_container_width=True)

    if play_clicked:
        lang_code, speaker_id = VOICE_OPTIONS[voice_choice]
        with st.spinner("Generating voice nudge..."):
            try:
                st.session_state.nudge_audio = synthesize_nudge(
                    plan["nudge"],
                    language_code=lang_code,
                    speaker=speaker_id,
                )
            except Exception as exc:
                st.error(f"Could not generate voice nudge: {exc}")

    if st.session_state.nudge_audio:
        st.audio(st.session_state.nudge_audio, format="audio/wav")

    if st.button("🔄 Start a Fresh Brain Dump", use_container_width=False):
        _clear_active_plan()
        st.rerun()