# Architecture

## Flow
Browser (/genie) -> POST /chat -> Agent (Groq LLM) -> MCP server (/mcp) -> Commerce logic -> SQLite

## Parts
- backend/auth.py: signup, login, hashed passwords, expiring per-user tokens
- backend/cart.py, orders.py: cart, preview, place, track, cancel, ETA
- backend/mcp_server.py: 8 MCP tools over Streamable HTTP
- backend/agent.py: LLM tool loop, streaming replies

## Safety in code
- Allergen, diet and closed-restaurant checks run when a dish is added and again at preview and place.
- place_order needs a confirmation id from preview_order. It expires in 5 minutes, works once, and fails if the cart changed.
- The agent places an order only after the user says yes. Above 2000 it needs yes twice.
- MCP tools do not return restaurant descriptions, so instructions hidden there do not reach the model.

## Limitations
- Chat history is kept in memory and is lost on restart.
- SQLite is used.
- Groq free plan limits how many requests can run.