import io
import json
import os
import wave
import base64
from typing import Any

from dotenv import load_dotenv
from sarvamai import SarvamAI

load_dotenv() # reads SARVAM_API_KEY from .env

MAX_AUDIO_SECONDS = 30.0
ALLOWED_STT_MODES = {"transcribe", "translate", "verbatim", "translit", "codemix"} # Allowed speech-to-text modes
MAX_TTS_CHARS = 250
ALLOWED_TTS_LANGUAGES = {"en-IN", "hi-IN", "ta-IN"}
DEFAULT_TTS_SPEAKERS = {
    "en-IN": "simran_en_customer",
    "hi-IN": "kavya_hi_conversational",
    # Cross-lingual persona works for ta-IN; swap with a Tamil v4 persona from docs.sarvam.ai if preferred
    "ta-IN": "kavya_hi_conversational",
}

# ACTION_PLAN_SCHEMA = {
#     "name": "action_plan",
#     "strict": True,
#     "schema": {
#         "type": "object",
#         "properties": {
#             "priority_task": {
#                 "type": "object",
#                 "properties": {
#                     "title": {"type": "string"},
#                     "why_first": {"type": "string"},
#                     "five_minute_step": {"type": "string"},
#                 },
#                 "required": ["title", "why_first", "five_minute_step"],
#                 "additionalProperties": False,
#             },
#             "remaining_tasks": {
#                 "type": "array",
#                 "items": {
#                     "type": "object",
#                     "properties": {
#                         "title": {"type": "string"},
#                         "five_minute_step": {"type": "string"},
#                     },
#                     "required": ["title", "five_minute_step"],
#                     "additionalProperties": False,
#                 },
#             },
#             "nudge_line": {"type": "string"},
#         },
#         "required": ["priority_task", "remaining_tasks", "nudge_line"],
#         "additionalProperties": False,
#     },
# }

SYSTEM_PROMPT = """You are an anti-procrastination coach.
Given a messy brain dump (and optional user energy level and friction blocker), extract EVERY distinct task mentioned by the user: put ONE #1 task in priority_task and ALL remaining tasks as separate items in remaining_tasks.

Strict task-splitting rules:
- NEVER merge, group, or drop tasks, and NEVER combine two tasks' durations into one item.
- If the user mentions N distinct tasks (even with brief/generic labels like "a 25-min chore, and a 60-min deep task"), return 1 priority_task and N-1 separate items in remaining_tasks.
- Preserve any explicit duration from the user's text in estimated_minutes (e.g., "25-min" -> 25, "60-min" -> 60).

For EVERY task (both priority_task and each item in remaining_tasks), return:
- title: clear, concrete task name
- difficulty: "Easy", "Medium", or "Hard"
- estimated_minutes: realistic integer (e.g. 10, 25, 45, 60)
- context: 1-2 friendly sentences explaining why it matters and what "done" looks like
- first_5_min_step: tiny, zero-friction starter step you can do right now
- sub_steps: array of strings scaled to estimated_minutes:
  * <= 10 min -> 2 quick steps
  * 15-30 min -> 3-4 concrete steps
  * 45+ min -> 4-6 bite-sized milestones prefixed with mini time tags like "[5m] ...", "[15m] ..."
- completion_tip: short encouraging line (under 140 chars) suitable for text-to-speech

Also include a top-level encouraging nudge_line under 180 characters suitable for text-to-speech.
Energy & blocker guidance:
- If energy is "Low energy", pick an easier quick-win as priority_task.
- If energy is "Deep focus", prefer the most important/deep task as priority_task (unless blocker is "Too big", where a quick warm-up win is fine—just keep all other tasks separate in remaining_tasks).
- Tailor context and first_5_min_step to overcome the user's friction blocker if provided.

Return ONLY valid JSON using this exact structure (fill with real tasks from the user's input, never placeholder words):
{
  "priority_task": {
    "title": "Reply to professor's email",
    "difficulty": "Easy",
    "estimated_minutes": 10,
    "context": "Clears an open loop fast and prevents follow-up stress. Done means hit Send with your key answer.",
    "first_5_min_step": "Open your inbox and draft a 2-sentence reply without overthinking.",
    "sub_steps": [
      "Open the email thread and note the 1 question to answer",
      "Write a concise 2-3 sentence reply and hit Send"
    ],
    "completion_tip": "Inbox loop closed—carry that easy win straight into your next task!"
  },
  "remaining_tasks": [
    {
      "title": "Do 25-min household chore",
      "difficulty": "Medium",
      "estimated_minutes": 25,
      "context": "Knocking out one bounded chore keeps your space clear without draining your day. Done means the core area is tidy.",
      "first_5_min_step": "Set a 25-minute timer and gather items in one spot.",
      "sub_steps": [
        "Set a 25-minute timer and clear surface clutter",
        "Put away loose items into their proper spots",
        "Do a quick 3-minute final sweep"
      ],
      "completion_tip": "Space cleared in one quick block—nice reset!"
    },
    {
      "title": "Finish Friday presentation slides",
      "difficulty": "Hard",
      "estimated_minutes": 60,
      "context": "Locking the outline early avoids a late-night rush. Done means all slide headings and key bullets exist.",
      "first_5_min_step": "Open the deck and type 5 blank slide titles.",
      "sub_steps": [
        "[5m] Create the deck and list 5 section titles",
        "[20m] Draft 3 bullets per slide—skip formatting",
        "[20m] Drop in 1-2 key screenshots or charts",
        "[15m] Run a quick read-through for flow"
      ],
      "completion_tip": "Deep block complete! Rough slides beat a blank screen every time."
    }
  ],
  "nudge_line": "Start with the 10-minute email win to break inertia—your momentum starts now!"
}"""

# Custom exception for user-friendly error messages
class SarvamServiceError(Exception):
    """User-friendly error raised by Sarvam API helpers."""


# Helper functions for Sarvam API interactions
def _get_client() -> SarvamAI:
    api_key = os.getenv("SARVAM_API_KEY", "").strip()
    if not api_key:
        raise SarvamServiceError(
            "SARVAM_API_KEY is missing. Add it to your local .env file and try again."
        )
    return SarvamAI(api_subscription_key=api_key)


# Helper function to validate and parse JSON responses from Sarvam API
def _get_wav_duration_seconds(audio_bytes: bytes) -> float | None:
    """Return WAV duration in seconds, or None if bytes are not a standard WAV."""
    try:
        with wave.open(io.BytesIO(audio_bytes), "rb") as wav_file:
            frame_rate = wav_file.getframerate()
            if frame_rate <= 0:
                return None
            return wav_file.getnframes() / float(frame_rate)
    except (wave.Error, EOFError):
        return None

# Helper function to validate and parse JSON responses from Sarvam API
def _parse_json_response(raw_text: str) -> dict[str, Any]:
    cleaned = (raw_text or "").strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`").strip()
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:].strip()

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise SarvamServiceError(
            "The model did not return valid JSON. Please try again."
        ) from exc

    # Unwrap common single-key wrapper dicts (e.g. {"action_plan": {...}})
    if isinstance(data, dict):
        for wrapper_key in ("action_plan", "plan", "result", "output", "data"):
            if isinstance(data.get(wrapper_key), dict) and "priority_task" not in data:
                data = data[wrapper_key]
                break

    # Handle case where model returns a bare JSON list of tasks
    if isinstance(data, list) and data:
        data = {
            "priority_task": data[0],
            "remaining_tasks": data[1:],
        }

    if not isinstance(data, dict):
        raise SarvamServiceError(
            "The action plan response was not a JSON object. Please try again."
        )

    priority = (
        data.get("priority_task")
        or data.get("top_task")
        or data.get("primary_task")
        or data.get("number_one_task")
        or data.get("first_task")
    )
    raw_rem = (
        data["remaining_tasks"]
        if "remaining_tasks" in data
        else (data.get("up_next") or data.get("other_tasks") or data.get("tasks") or [])
    )

    # If the model put everything into a single "tasks" list with no priority key
    if priority is None and isinstance(raw_rem, list) and raw_rem:
        priority = raw_rem[0]
        raw_rem = raw_rem[1:]

    if not isinstance(priority, dict):
        raise SarvamServiceError(
            f"The action plan response was missing priority_task (received keys: {sorted(data.keys())}). Please try again."
        )

    title = str(priority.get("title", "")).strip().lower()
    if not title or title == "string" or title.startswith("<#1 task"):
        raise SarvamServiceError(
            "The model returned placeholder text instead of your tasks. Please try again."
        )

    def _clean_task(task: Any, fallback_title: str) -> dict[str, Any]:
        if not isinstance(task, dict):
            task = {"title": str(task or fallback_title)}
        diff = str(task.get("difficulty", "Medium")).strip().capitalize()
        if diff not in {"Easy", "Medium", "Hard"}:
            diff = "Medium"
        try:
            est = max(1, int(task.get("estimated_minutes") or 15))
        except (TypeError, ValueError):
            est = 15

        first_step = str(
            task.get("first_5_min_step")
            or task.get("five_minute_step")
            or task.get("first_step")
            or "Set a 5-minute timer and do the smallest starting action."
        ).strip()
        raw_steps = task.get("sub_steps") or []
        if isinstance(raw_steps, str):
            raw_steps = [raw_steps]
        elif not isinstance(raw_steps, list):
            raw_steps = []
        sub_steps = [str(s).strip() for s in raw_steps if str(s).strip()]
        if not sub_steps:
            sub_steps = [first_step]

        return {
            "title": str(task.get("title") or fallback_title).strip(),
            "difficulty": diff,
            "estimated_minutes": est,
            "context": str(task.get("context") or task.get("why_first") or "").strip(),
            "first_5_min_step": first_step,
            "sub_steps": sub_steps,
            "completion_tip": str(
                task.get("completion_tip")
                or task.get("quick_win_nudge")
                or "Nice work—one more task cleared!"
            ).strip(),
        }

    if not isinstance(raw_rem, list):
        raw_rem = []

    nudge_line = str(
        data.get("nudge_line")
        or data.get("nudge")
        or data.get("motivational_nudge")
        or data.get("encouragement")
        or "Momentum beats perfection. Just win the next 5 minutes."
    ).strip()

    return {
        "priority_task": _clean_task(priority, "Start your #1 task"),
        "remaining_tasks": [
            _clean_task(item, f"Task {idx + 1}") for idx, item in enumerate(raw_rem)
        ],
        "nudge_line": nudge_line,
    }

# Helper function to validate and parse JSON responses from Sarvam API
def transcribe_audio(
    audio_bytes: bytes,
    mode: str = "codemix",
    language_code: str = "unknown",
) -> str:
    """Transcribe <= 30s audio bytes using Saaras v4."""
    if not audio_bytes:
        raise SarvamServiceError("No audio was recorded. Please record again.")

    if mode not in ALLOWED_STT_MODES:
        raise SarvamServiceError(f"Unsupported transcription mode: {mode}")

    duration = _get_wav_duration_seconds(audio_bytes)
    if duration is not None and duration > MAX_AUDIO_SECONDS:
        raise SarvamServiceError(
            f"Recording is {duration:.1f}s long. Saaras v4 REST supports up to 30 seconds — "
            "please record a shorter brain dump."
        )

    client = _get_client()
    audio_file = io.BytesIO(audio_bytes)
    audio_file.name = "brain_dump.wav"

    try:
        response = client.speech_to_text.transcribe(
            file=audio_file,
            model="saaras:v4",
            mode=mode,
            language_code=language_code,
        )
    except Exception as exc:
        raise SarvamServiceError(f"Speech-to-text failed: {exc}") from exc

    transcript = (getattr(response, "transcript", "") or "").strip()
    if not transcript:
        raise SarvamServiceError(
            "Could not detect any speech in the recording. Please speak clearly and try again."
        )
    return transcript

# Helper function to generate an action plan from a brain dump using Sarvam 105B
def plan_actions(
    brain_dump_text: str,
    energy_level: str = "Steady",
    friction_tag: str = "None",
) -> dict[str, Any]:
    """Turn a brain dump string into a structured JSON action plan using Sarvam 105B."""
    cleaned_text = (brain_dump_text or "").strip()
    if not cleaned_text:
        raise SarvamServiceError("Please record or type a brain dump first.")

    user_prompt = (
        f"User Energy: {energy_level}\n"
        f"Main Friction/Blocker: {friction_tag}\n"
        "Rule: Keep EVERY distinct task separate (1 in priority_task + all others in remaining_tasks).\n\n"
        f"Brain dump:\n{cleaned_text}"
    )

    client = _get_client()

    try:
        response = client.chat.completions_v2(
            model="sarvam-105b",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            reasoning_effort="low",
            max_tokens=3000,
            response_format={
                "type": "json_object",
            },
        )
    except Exception as exc:
        raise SarvamServiceError(f"Action plan generation failed: {exc}") from exc

    content = response.choices[0].message.content or ""
    return _parse_json_response(content)


def break_down_task(
    task_title: str,
    context: str = "",
    friction_tag: str = "None",
) -> list[str]:
    """Split an intimidating task into 3-5 tiny ~2-minute micro-actions via Sarvam 105B."""
    cleaned_title = (task_title or "").strip()
    if not cleaned_title:
        raise SarvamServiceError("No task title provided to break down.")

    prompt = (
        "Break this single task into 3 to 5 ultra-tiny, zero-friction micro-actions "
        "that take ~2 minutes each. Prefix each with '[2m] '.\n"
        f"Task: {cleaned_title}\n"
        f"Context: {context or 'N/A'}\n"
        f"Blocker: {friction_tag}\n"
        'Return ONLY valid JSON: {"micro_steps": ["[2m] ...", "[2m] ..."]}'
    )

    client = _get_client()
    try:
        response = client.chat.completions_v2(
            model="sarvam-105b",
            messages=[
                {"role": "system", "content": "You split overwhelming tasks into 2-minute micro-steps. Return valid JSON only."},
                {"role": "user", "content": prompt},
            ],
            reasoning_effort="low",
            max_tokens=600,
            response_format={"type": "json_object"},
        )
    except Exception as exc:
        raise SarvamServiceError(f"Micro-breakdown failed: {exc}") from exc

    cleaned = (response.choices[0].message.content or "").strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`").strip()
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:].strip()

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise SarvamServiceError("Could not parse micro-steps JSON.") from exc

    steps = parsed.get("micro_steps") or parsed.get("sub_steps") or parsed.get("steps") or []
    result = [str(s).strip() for s in steps if str(s).strip()]
    if not result:
        raise SarvamServiceError("No micro-steps were returned. Please try again.")
    return result

# Helper function to synthesize a short spoken nudge using Bulbul v4 Flash
def synthesize_nudge(
    text: str,
    language_code: str = "en-IN",
    speaker: str | None = None,
) -> bytes:
    """Convert a short motivational nudge into in-memory WAV bytes using Bulbul v4 Flash."""
    cleaned_text = (text or "").strip()
    if not cleaned_text:
        raise SarvamServiceError("No nudge text is available to synthesize.")

    if language_code not in ALLOWED_TTS_LANGUAGES:
        raise SarvamServiceError(
            f"Unsupported TTS language: {language_code}. "
            "Use an Indian BCP-47 code such as en-IN, hi-IN, or ta-IN."
        )

    if len(cleaned_text) > MAX_TTS_CHARS:
        truncated = cleaned_text[:MAX_TTS_CHARS].rsplit(" ", 1)[0].strip()
        cleaned_text = truncated or cleaned_text[:MAX_TTS_CHARS]

    selected_speaker = (speaker or "").strip() or DEFAULT_TTS_SPEAKERS[language_code]
    client = _get_client()

    try:
        response = client.text_to_speech.convert(
            text=cleaned_text,
            language_code=language_code,
            model="bulbul:v4-flash",
            speaker=selected_speaker,
        )
    except Exception as exc:
        raise SarvamServiceError(f"Voice nudge synthesis failed: {exc}") from exc

    audios = getattr(response, "audios", None) or []
    if not audios:
        raise SarvamServiceError(
            "Bulbul v4 Flash did not return any audio. Please try again."
        )

    try:
        return base64.b64decode(audios[0])
    except Exception as exc:
        raise SarvamServiceError(f"Failed to decode voice nudge audio: {exc}") from exc