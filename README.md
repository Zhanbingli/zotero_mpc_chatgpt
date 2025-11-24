Zotero RAG MCP prototype
========================

Goal: local service that reads your Zotero library (~/zotero) and exposes search/answer APIs, then an MCP server/tool so ChatGPT can cite your papers.

Quick start (once dependencies are installed):
- Create a venv: `python -m venv .venv && source .venv/bin/activate`
- Install deps: `pip install -r requirements.txt`
- Run sample listing: `python scripts/list_sample_items.py`

Ingest and search:
- Ensure Zotero attachments are downloaded locally (Zotero Preferences → Sync → File Syncing → Download files “at sync time”).
- Ingest PDFs to Chroma: `python scripts/ingest_zotero.py --limit 20` (adjust limit or omit to index all). First run will download the embedding model (BAAI/bge-small-en-v1.5).
- Search chunks: `python scripts/search_chunks.py "your query"`

Run the API:
- Start the service: `uvicorn app.api:app --reload --port 8000`
- Health check: `curl http://127.0.0.1:8000/health`
- Search: `curl "http://127.0.0.1:8000/search?q=tuberculous%20meningitis&top_k=5"`
- Answer draft: `curl -X POST http://127.0.0.1:8000/answer -H "Content-Type: application/json" -d '{"query":"What is TB meningitis treatment?"}'`
- The `/answer` endpoint returns a stitched draft plus the retrieved context and citation list so a client (ChatGPT) can turn it into a final answer.

ChatGPT integration (custom tool / MCP-style):
- Run the service locally (port 8000). In ChatGPT “Create a new tool” (or MCP config), define an HTTP tool with:
  - `GET /search` parameters: `q` (string, required), `top_k` (int, default 5, max 20).
  - `POST /answer` body: `{ "query": "string", "top_k": 5 }`.
- Prompt pattern for ChatGPT: “Use the tool to fetch context, then answer concisely and cite with the provided `id` (e.g., #1) or `[title, year, page]`. If nothing is retrieved, say so.”
- If you prefer MCP config files, point to `http://localhost:8000` and expose `/search` and `/answer` as tools; the service requires no auth on localhost.

MCP server (for ChatGPT desktop “Add MCP server”):
- Install deps: `pip install -r requirements.txt` (includes `mcp[server]`).
- Ingest your library (see above), then run the MCP server (stdio): `python -m app.mcp_server`
- Create an `mcp.json` (example) and let ChatGPT point to it:
  ```json
  {
    "mcpServers": {
      "zotero-rag": {
        "command": "python",
        "args": ["-m", "app.mcp_server"],
        "cwd": "/Users/you/learn_project/chat_mcp"
      }
    }
  }
  ```
- Tools exposed:
  - `search_zotero(query: str, top_k: int=5)` → returns chunk list with ids for citation.
  - `answer_zotero(query: str, top_k: int=5)` → returns draft answer + citations + context; model should cite using the `id` fields (e.g., `#1`).
- Recommended prompt to set in tool description: “Call `answer_zotero` first. If no citations returned, say you have no sources. Always cite using the provided ids.”

Structure (current):
- app/zotero_reader.py: read Zotero sqlite + resolve attachments
- app/ingest.py: extract PDF text, chunk, embed, and store in Chroma
- app/embed.py: sentence-transformer embedder wrapper
- app/retriever.py: query Chroma collection
- app/answer.py: simple RAG assembler (returns context + citation list)
- app/config.py: runtime settings (paths/model, env-driven)
- app/api.py: FastAPI service exposing /search and /answer
- scripts/list_sample_items.py: list a few items with title/year/attachment path
- scripts/ingest_zotero.py: ingest PDFs into Chroma
- scripts/search_chunks.py: run a semantic search over ingested chunks
- data/: placeholder for future vector index

Next steps (planned):
- Extract PDF text, chunk, embed into local vector DB
- FastAPI for /search and /answer
- MCP server/tool wiring
