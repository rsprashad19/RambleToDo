# RambleToDo (Voice-to-Task Agent)

A voice-first anti-procrastination web app built for **Resolution 05 — Stop Procrastinating** at the **Sarvam AI Year-End Hackathon (Dec 25–30, 2026)** (`#SarvamYearEndHackathon`).

> **Status:** Working End-to-End Prototype (Sarvam Combo A + Auth & Persistence)

## Overview

When you have too many pending tasks, deciding where to start often triggers avoidance. **RambleToDo** turns an unstructured voice note (English, Indian languages, or code-mixed speech like Tanglish/Hinglish) or text brain-dump into a prioritized, energy-aware action plan with a concrete **5-minute starter step**, duration-scaled sub-steps, and a spoken motivational nudge.

## How It Works (Sarvam AI Combo A Pipeline)

1. **Saaras v4 (`saaras:v4` — Voice STT):** Transcribes a voice dump (up to 30s) using selectable modes (`codemix`, `transcribe`, `translate`). Includes a **Type / Paste** tab as an instant text fallback.
2. **Sarvam 105B (`sarvam-105b` — Action Planner):** Extracts tasks, estimates difficulty (`Easy` / `Medium` / `Hard`) and duration (`~Xm`), picks your **#1 Focus Task**, and generates motivation context, a friction-free `first_5_min_step`, duration-scaled `sub_steps`, and a completion tip.
3. **Bulbul v4 Flash (`bulbul:v4-flash` — Voice Nudge):** Plays a brief spoken motivational nudge to help you get over the starting hump.

## Implemented Features

- [x] **Dual Input (`Voice Dump` max 30s & `Type / Paste`)** with `Saaras v4` mode selection (`codemix`, `transcribe`, `translate`)
- [x] **Anti-Procrastination Context Controls:**
  - **Current Energy** selector (`Low energy`, `Steady`, `Deep focus`) so the #1 task matches your capacity
  - **Stuck? Why am I avoiding this?** friction tag (`Unclear`, `Too big`, `Boring`, `Tired`) to tailor the starter step
- [x] **Duration-Scaled Sub-Steps & Momentum Tracking:** Interactive sub-step checkboxes with live progress (`e.g., 3/3`) and a persistent **Completed Tasks** sidebar history
- [x] **Credits-Safe Execution:** Sarvam API calls run **only** when clicking **⚡ Build My Action Plan**
- [x] **Spoken Motivational Nudge** via `Bulbul v4 Flash`
- [x] **Authentication & Guest Demo Mode (`auth_db.py`):**
  - Local **Log In / Create Account** backed by SQLite (`rambletodo.db`) with `PBKDF2-HMAC` salted password hashing and saved task history
  - **Continue as Guest (Demo)** for instant 1-click access (no signup wall)
  - **Continue with Google** via Streamlit OIDC (`st.login()` / `Authlib`), with graceful fallback (`setup pending`) when OAuth secrets are not configured

## Tech Stack

- **Frontend / App:** Streamlit (dark-themed custom UI)
- **AI APIs (Sarvam AI Combo A):** `saaras:v4`, `sarvam-105b`, `bulbul:v4-flash`
- **Auth & Persistence:** Python `sqlite3` + `hashlib.pbkdf2_hmac` + Streamlit OIDC (`Authlib`)

## Project Structure

- `app.py` — Streamlit UI, auth tabs, energy/friction controls, action plan cards, and sidebar history
- `sarvam_service.py` — Sarvam AI integration (`saaras:v4`, `sarvam-105b`, `bulbul:v4-flash`)
- `auth_db.py` — SQLite database helper for user accounts and task/plan persistence
- `requirements.txt` — Python dependencies
- `.gitignore` — Excludes `.env`, `*.wav`, `*.db`, and `.streamlit/secrets.toml`

## Setup & Run (Local)

1. **Clone the repository:**

   ```bash
   git clone https://github.com/rsprashad19/brain-dump-agent.git
   cd brain-dump-agent
   ```

2. **Create and activate a virtual environment, then install dependencies:**

   ```bash
   python -m venv .venv
   # Windows PowerShell:
   .\.venv\Scripts\Activate.ps1
   # macOS / Linux:
   # source .venv/bin/activate

   pip install -r requirements.txt
   ```

3. **Configure your Sarvam API key:**
   Create a `.env` file in the project root (**never** commit this file):

   ```env
   SARVAM_API_KEY=your_sarvam_api_key_here
   ```

4. **(Optional) Enable Google Sign-In:**
   - Ensure `Authlib>=1.3.2` is installed.
   - In Google Cloud Console, create an **OAuth 2.0 Web Client** with authorized redirect URI:
     - Local: `http://localhost:8501/oauth2callback`
     - Deployed (if applicable): `https://<your-app>.streamlit.app/oauth2callback`
   - Add your `[auth]` credentials to `.streamlit/secrets.toml` (**keep in `.gitignore`**).
   - _If skipped, the app still works seamlessly via **Log In / Create Account** or **Continue as Guest (Demo)**._

5. **Launch the app:**

   ```bash
   streamlit run app.py
   ```

## Common Pitfalls & Tips (Where Users Usually Go Wrong)

- **Windows PowerShell `pip freeze > requirements.txt` encoding issue:** PowerShell's `>` operator writes **UTF-16 LE** by default, which can break `pip install -r requirements.txt` on Linux / Streamlit Cloud, and `pip freeze` often adds Windows-specific packages. Keep `requirements.txt` saved as **UTF-8** with only your direct dependencies.
- **Accidentally committing secrets or local data:** Never stage or push `.env`, `.streamlit/secrets.toml`, `*.db` (`rambletodo.db`), or `*.wav` recordings. Verify with `git status` before every commit.
- **`Continue with Google (setup pending)` appears disabled:** This is expected when `.streamlit/secrets.toml` is missing Google OAuth settings or `Authlib` isn't configured. Also double-check that your Google Cloud Console redirect URI ends in `/oauth2callback` and matches your exact port/domain (`localhost:8501` vs. deployed URL). Use **Create Account** or **Continue as Guest (Demo)** if you don't need Google OAuth locally.
- **Code-mixed speech not transcribing cleanly:** If you speak Tanglish, Hinglish, or switch between languages mid-sentence, make sure **Transcription Mode (`Saaras v4`)** is set to **`codemix`** rather than `transcribe` or `translate`.
- **Missing `.env` / `SARVAM_API_KEY` errors:** Ensure `.env` sits in the project root (next to `app.py`) with the exact variable name `SARVAM_API_KEY`, or configure it in your hosting platform's Secrets manager when deploying.
- **Expecting Guest Mode to behave like a signed-in account:** **Continue as Guest (Demo)** is designed for quick, zero-friction demos; sign in with an account if you want your focus history saved across sessions in SQLite.
- **Voice clips longer than 30 seconds or double-clicking:** Keep `Voice Dump` recordings at or under 30 seconds, and wait for **⚡ Build My Action Plan** to finish before clicking again so you don't trigger duplicate API calls.

## Note

Built incrementally over a 5-day sprint (Dec 25–30, 2026) for the Sarvam AI Year-End Hackathon (`#SarvamYearEndHackathon`).
