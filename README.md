# AI Interviewer

AI Interviewer is a Streamlit app for role- and resume-based mock interviews. It supports login/registration, a guest demo, adaptive Text interviews, Beyond Presence Video interviews, and partial scorecards.

## Requirements

- Python 3.10 or newer
- A Groq API key for question generation and scoring
- A Beyond Presence API key for Video mode and the informational usage balance

Text mode remains available when the Beyond Presence key or service is unavailable. The project reads keys from `.env` or Streamlit secrets.

## Set up on Windows

From the project directory, run these commands in PowerShell:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

If `.env` already exists, keep it and edit it rather than overwriting it. Replace placeholder values with your own provider keys. Never put real keys in source files or commit `.env`. The local account database (`users.db`) stores account information; interview answers and scorecards are not persisted between sessions. The database is excluded from Git.

## Run the application

Start one Streamlit server from the activated environment:

```powershell
python -m streamlit run app.py --server.port 8501
```

Open `http://localhost:8501`. Use the landing page to log in, create an account, or enter the guest demo. Allow microphone access for Video mode. Stop the server with **Ctrl+C** in the terminal where it was started.

Text mode supports up to 15 minutes and 10–15 adaptive questions. Video mode continues until **Stop Interview** or a Beyond Presence provider/account limit. Both modes can produce scorecards from partial interviews; if no answers were received, the scorecard reports insufficient response data instead of inventing scores.

Streamlit reruns the app script inside the existing server. `st.rerun()` and timer fragments do not start extra Python servers. Avoid running the launch command in multiple terminals. If port 8501 is already occupied, first check the terminal that started the existing app before choosing another port.

## Run tests

```powershell
$env:PYTHON_DOTENV_DISABLED = '1'
python -m unittest discover -s tests -v
Remove-Item Env:PYTHON_DOTENV_DISABLED
```

The tests mock provider calls. They do not verify live Groq or Beyond Presence API access, microphone permissions, or provider-side video behavior.

## Troubleshooting

- **Missing key:** confirm `.env` contains the key names shown in `.env.example`, then restart the app.
- **Video does not load or audio is unavailable:** check browser microphone permissions and provider availability; use the in-app link to open the Beyond Presence call in a new tab if needed.
- **`ConnectionResetError [WinError 10054]`:** a peer closing a browser/WebSocket connection can produce a reset notification in Streamlit's Windows asyncio logs. The app does not create or manage server subprocesses, and it cannot suppress errors raised inside Streamlit's transport layer. If the error occurs during an otherwise active session, save the server log and report the exact steps that reproduce it.

## Safe Git handling

`.gitignore` excludes `.env` variants, `.streamlit/secrets.toml`, `users.db`, virtual environments, caches, and local editor files. Before committing, review `git status --short`, stage only intended source/docs/tests, and confirm secret/database files are ignored. Do not use `git add .` without reviewing the full staging set.
