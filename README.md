# Agentic AI Structured Learning Path & Journey Builder (MVP)

An intelligent, graph-based learning path generator and adaptive tutor.
Give it a goal ("Learn Quantum Computing"), and it will:

1. **Ingest** legal, TOS-compliant educational content (Wikipedia, YouTube Data API + captions, MIT OpenCourseWare RSS).
2. **Construct** a Prerequisite Knowledge Graph (a DAG) using Claude 3.5 Sonnet with structured JSON output, validated with `networkx`.
3. **Orchestrate** an adaptive tutorial with LangGraph: micro-lessons, mastery quizzes, and prerequisite-based unlocking.

## Architecture

```
learning-path-builder/
├── app/
│   ├── config.py                # env-based settings
│   ├── tools/                   # Phase A: ingestion tools
│   │   ├── wikipedia_tool.py    # MediaWiki API
│   │   ├── youtube_tool.py      # YouTube Data API v3 + youtube-transcript-api
│   │   └── mit_ocw_tool.py      # MIT OCW public RSS feed
│   ├── graph/                   # Phase B: Auto-HKG (Hierarchical Knowledge Graph)
│   │   ├── schema.py            # Pydantic models: ConceptNode, PrerequisiteEdge, KnowledgeGraph, MasteryState
│   │   ├── builder.py           # Claude structured-JSON DAG generation + repair loop
│   │   └── validator.py         # networkx: acyclicity check, topo sort, unlock logic
│   ├── agent/
│   │   └── orchestrator.py      # Phase C: LangGraph adaptive tutor (lesson -> quiz -> grade -> unlock)
│   └── api/
│       └── main.py              # FastAPI REST endpoints
├── frontend/
│   └── streamlit_app.py         # Streamlit UI (Mermaid graph + tutor + quiz)
├── requirements.txt
└── .env.example
```

## Data Flow

```
User goal
   │
   ▼
Phase A: fetch_wikipedia_summary / fetch_youtube_tutorials / fetch_mit_ocw_materials
   │  (aggregated source bundle)
   ▼
Phase B: build_knowledge_graph()  →  Claude (structured JSON)  →  Pydantic  →  networkx DAG validation
   │  (KnowledgeGraph: nodes + prerequisite edges)
   ▼
SessionStore.create() → MasteryState initialized (root nodes "available", rest "locked")
   │
   ▼
Phase C (loop): get_lesson_and_quiz() → Claude micro-lesson + MCQ quiz (LangGraph 2-node graph)
   │
   ▼
submit_answers() → grade → update MasteryState → unlock_next_nodes() (networkx) → pick_next_node()
   │
   └──► repeat until every node is "mastered"
```

## Setup

```bash
cd learning-path-builder
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
# Edit .env and fill in:
#   ANTHROPIC_API_KEY   (https://console.anthropic.com/)
#   YOUTUBE_API_KEY     (https://console.cloud.google.com/apis/library/youtube.googleapis.com)
```

## Running

**Terminal 1 - backend:**
```bash
uvicorn app.api.main:app --reload --port 8000
```

**Terminal 2 - frontend:**
```bash
streamlit run frontend/streamlit_app.py
```

Then open the Streamlit URL (usually `http://localhost:8501`), enter a goal like
"Master Data Structures", and click **Build my learning path**.

## API Reference

| Method | Path                        | Description                                             |
|--------|-----------------------------|----------------------------------------------------------|
| POST   | `/build-path`               | Ingest sources, build + validate DAG, start a session     |
| GET    | `/graph/{session_id}`       | Get graph (nodes/edges/mermaid) + mastery progress        |
| GET    | `/tutor/next/{session_id}`  | Get lesson + quiz for the current unlocked concept        |
| POST   | `/tutor/answer`             | Submit quiz answers, get score + updated mastery/unlocks   |
| GET    | `/health`                   | Liveness check                                             |

## Design notes / MVP limitations

- **Session storage** is in-memory (`SessionStore` in `app/agent/orchestrator.py`).
  Swap for Redis or Postgres before any multi-worker/production deployment — as written,
  it will not survive a process restart or work correctly behind multiple uvicorn workers.
- **TOS compliance**: all three ingestion tools use official public APIs/feeds
  (MediaWiki REST API, YouTube Data API v3 + captions endpoint, MIT OCW's published
  RSS feed) rather than scraping. You must supply your own API keys and respect each
  service's rate limits and usage policies.
- **Graph size** is capped by `MAX_GRAPH_NODES` (default 25) to keep lessons/quizzes
  tractable for an MVP; raise it in `.env` for deeper paths.
- **Repair loop**: if Claude's DAG output fails JSON parsing, schema validation, or
  acyclicity, `build_knowledge_graph()` automatically retries with a repair prompt
  (up to `MAX_REPAIR_ATTEMPTS = 2` in `app/graph/builder.py`).
- **Mastery threshold** defaults to 70% (`MASTERY_PASS_THRESHOLD` in `app/config.py`).
  A node's dependents only unlock once every prerequisite score is at/above this bar.
- Swap `ANTHROPIC_MODEL` in `.env` to any current Claude model string your account
  has access to.
