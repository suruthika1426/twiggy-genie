# Twiggy Genie


## Live demo
- Web app: https://twiggy-genie-r7vd.onrender.com/genie
- API docs: https://twiggy-genie-r7vd.onrender.com/docs
- MCP endpoint: https://twiggy-genie-r7vd.onrender.com/mcp

To get a test token, send `POST /api/eval/token` from the API docs page and use the token as a Bearer token for `/mcp`.

The free server sleeps when idle, so the first request can take about a minute.

A food ordering backend with an AI chat agent. You can search restaurants, view menus, manage a cart and place orders through the API or by chatting with the agent.

## Features

- Signup and login with token-based authentication
- Restaurant search and menus
- Cart management
- Order preview, placement, tracking and cancellation
- AI chat agent (`/chat`) that calls tools such as restaurant search

## Tech stack

Python, FastAPI, SQLAlchemy, MCP, Groq

## Setup (Windows PowerShell)

```powershell
git clone https://github.com/suruthika1426/twiggy-genie.git
cd twiggy-genie
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python backend/database.py
```

Create a `.env` file in the project root with your Groq API key:

```
GROQ_API_KEY=your_key_here
```

## Run

```powershell
cd backend
python -m uvicorn main:app
```

Open http://127.0.0.1:8000/docs. Use port 8000.

## Using the chat agent

1. Create an account with `POST /auth/signup`.
2. Log in with `POST /auth/login` and copy the token.
3. Click **Authorize** and paste the token.
4. Send a message to `POST /chat`:

```json
{ "message": "Show me the restaurants" }
```

The reply is streamed as NDJSON (one JSON object per line).

## Eval results
Models: openai/gpt-oss-120b (intents 1-12), openai/gpt-oss-20b (intents 13-25), because of Groq free plan limits.
If the agent did not preview, the script sends one follow-up message.

- Runs: 25
- Task success: 16/25
- Constraint violations: 1
- Average tool calls: 4.3
- Average latency: 48.2s (includes rate-limit waits)
- Tokens in/out: 207113/7265
- Cost: 0 (free plan)
- Failed intent ids: [4, 5, 13, 14, 15, 16, 20, 22, 23]
- Runs with errors: 3
