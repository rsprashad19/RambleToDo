import html
import json
import streamlit as st
import streamlit.components.v1 as components

from sarvam_service import plan_actions, transcribe_audio, synthesize_nudge

st.set_page_config(
    page_title="RambleToDo · Sarvam AI",
    page_icon="⚡",
    layout="centered",
    initial_sidebar_state="collapsed",
)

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

    if isinstance(top, dict):
        top_title = top.get("title") or top.get("task") or str(top)
        first_step = (
            top.get("first_minute_step")
            or top.get("first_step")
            or top.get("five_min_step")
            or top.get("starter_step")
            or raw.get("first_step")
            or "Open the file or app you need and write one bullet line."
        )
        reason = top.get("why_first") or top.get("reason") or top.get("why") or raw.get("reason") or ""
    else:
        top_title = str(top or "Start your smallest high-impact task")
        first_step = (
            raw.get("first_step")
            or raw.get("five_min_step")
            or raw.get("starter_step")
            or "Set a 5-minute timer and do just the first tiny action."
        )
        reason = raw.get("reason") or raw.get("why") or ""

    remaining_raw = raw.get("remaining_tasks") or raw.get("other_tasks") or raw.get("tasks") or []
    remaining = []
    for item in remaining_raw:
        if isinstance(item, dict):
            remaining.append(
                {
                    "title": item.get("title") or item.get("task") or "Task",
                    "step": item.get("five_minute_step") or item.get("first_step") or item.get("five_min_step") or item.get("starter_step") or "",
                }
            )
        else:
            remaining.append({"title": str(item), "step": ""})

    nudge = (
        raw.get("nudge_line")
        or raw.get("nudge")
        or raw.get("motivational_nudge")
        or raw.get("encouragement")
        or "Momentum beats perfection. Just win the next 5 minutes."
    )

    return {
        "top_title": str(top_title),
        "first_step": str(first_step),
        "reason": str(reason),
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
                raw_plan = plan_actions(brain_dump)
                st.session_state.plan = normalize_plan(raw_plan)
                st.session_state.plan_id += 1
                st.session_state.nudge_audio = None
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
    pid = st.session_state.plan_id

    if st.session_state.transcript:
        safe_tx = html.escape(st.session_state.transcript)
        st.markdown(
            f'<div class="glass-card transcript-box">'
            f'<div class="card-label violet">Transcript · Saaras v4</div>'
            f'<div>“{safe_tx}”</div></div>',
            unsafe_allow_html=True,
        )

    safe_top = html.escape(plan["top_title"])
    safe_step = html.escape(plan["first_step"])
    safe_reason = f'<p style="color:#94A3B8; font-size:0.86rem; margin:0.55rem 0 0;">{html.escape(plan["reason"])}</p>' if plan["reason"] else ""

    st.markdown(
        f'<div class="priority-card">'
        f'<div class="card-label">🎯 #1 Task to Start RIGHT NOW</div>'
        f'<div class="priority-title">{safe_top}</div>'
        f'<div class="step-box"><strong>First 5-minute step:</strong> {safe_step}</div>'
        f'{safe_reason}</div>',
        unsafe_allow_html=True,
    )

    render_focus_timer(300)

    # Interactive Momentum Tracker (never re-calls API)
    top_done = st.checkbox("Mark #1 5-minute starter step done", key=f"done_top_{pid}")
    remaining_done = []

    if plan["remaining"]:
        st.markdown("#### 🗂️ Up Next")
        for idx, item in enumerate(plan["remaining"]):
            label = item["title"]
            if item["step"]:
                label = f"{item['title']} — *{item['step']}*"
            remaining_done.append(st.checkbox(label, key=f"done_{pid}_{idx}"))

    total_items = 1 + len(remaining_done)
    completed = int(top_done) + sum(int(x) for x in remaining_done)
    st.progress(completed / total_items, text=f"Momentum: {completed}/{total_items} completed")
    if completed == total_items:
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
        st.session_state.transcript = None
        st.session_state.plan = None
        st.session_state.nudge_audio = None
        st.rerun()