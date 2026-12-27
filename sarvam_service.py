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
Given a messy brain dump, pick ONE #1 task to start RIGHT NOW (high impact or quick momentum win), list any remaining tasks, and write a tiny concrete 5-minute starter step for every task.
Also include a short encouraging nudge_line under 180 characters suitable for text-to-speech.

Return ONLY valid JSON using this exact structure (fill with real tasks from the user's input, never placeholder words):
{
  "priority_task": {
    "title": "Reply to friend's message",
    "why_first": "Quick win that clears mental clutter immediately.",
    "five_minute_step": "Open the chat app and send a 2-sentence reply."
  },
  "remaining_tasks": [
    {
      "title": "Do daily knee rehab exercises",
      "five_minute_step": "Lay out the mat and start the first set of stretches."
    }
  ],
  "nudge_line": "One quick reply gets your momentum rolling—start there!"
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

    required_keys = {"priority_task", "remaining_tasks", "nudge_line"}
    if not isinstance(data, dict) or not required_keys.issubset(data.keys()):
        raise SarvamServiceError(
            "The action plan response was missing expected fields. Please try again."
        )

    priority = data.get("priority_task")
    if not isinstance(priority, dict):
        raise SarvamServiceError(
            "The priority task format was invalid. Please try again."
        )

    title = str(priority.get("title", "")).strip().lower()
    if not title or title == "string" or title.startswith("<#1 task"):
        raise SarvamServiceError(
            "The model returned placeholder text instead of your tasks. Please try again."
        )

    return data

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
def plan_actions(brain_dump_text: str) -> dict[str, Any]:
    """Turn a brain dump string into a structured JSON action plan using Sarvam 105B."""
    cleaned_text = (brain_dump_text or "").strip()
    if not cleaned_text:
        raise SarvamServiceError("Please record or type a brain dump first.")

    client = _get_client()

    try:
        response = client.chat.completions_v2(
            model="sarvam-105b",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": cleaned_text},
            ],
            reasoning_effort="low",
            max_tokens=1500,
            response_format={
                "type": "json_object",
            },
        )
    except Exception as exc:
        raise SarvamServiceError(f"Action plan generation failed: {exc}") from exc

    content = response.choices[0].message.content or ""
    return _parse_json_response(content)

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