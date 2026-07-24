"""
FastAPI application exposing the Learning Path Builder MVP.

Endpoints:
  POST /build-path        -> ingest sources, build + validate the DAG, start a session
  GET  /graph/{session_id} -> retrieve the graph (for Mermaid rendering) + progress
  GET  /tutor/next/{session_id} -> get lesson + quiz for the current node
  POST /tutor/answer      -> submit quiz answers, get score + mastery update
  GET  /health            -> liveness check
"""
from typing import List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.tools.wikipedia_tool import fetch_wikipedia_summary
from app.tools.youtube_tool import fetch_youtube_tutorials
from app.tools.mit_ocw_tool import fetch_mit_ocw_materials
from app.graph.builder import build_knowledge_graph
from app.graph.validator import validate_dag, InvalidGraphError
from app.agent.orchestrator import (
    SessionStore, get_lesson_and_quiz, submit_answers, get_progress,
)

app = FastAPI(
    title="Agentic AI Learning Path Builder",
    description="Graph-based, adaptive learning path generator and tutor.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class BuildPathRequest(BaseModel):
    goal: str
    max_youtube_results: int = 3
    max_ocw_results: int = 5


class BuildPathResponse(BaseModel):
    session_id: str
    goal: str
    nodes: list
    edges: list
    mermaid: str


class AnswerRequest(BaseModel):
    session_id: str
    node_id: str
    user_answers: List[int]


def _graph_to_mermaid(kg) -> str:
    lines = ["graph TD"]
    difficulty_labels = {1: "🟢", 2: "🟢", 3: "🟡", 4: "🟠", 5: "🔴"}
    for n in kg.nodes:
        label = f"{difficulty_labels.get(n.difficulty, '')} {n.title}".replace('"', "'")
        lines.append(f'    {n.id}["{label}"]')
    for e in kg.edges:
        lines.append(f"    {e.source} --> {e.target}")
    return "\n".join(lines)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/build-path", response_model=BuildPathResponse)
def build_path(req: BuildPathRequest):
    """Phase A + B: ingest sources, build the prerequisite DAG, start a tutoring session."""
    goal = req.goal.strip()
    if not goal:
        raise HTTPException(400, "goal must not be empty")

    try:
        wiki = fetch_wikipedia_summary(goal)
    except Exception as e:
        wiki = {"found": False, "error": str(e)}

    try:
        youtube = fetch_youtube_tutorials(goal, max_results=req.max_youtube_results)
    except Exception as e:
        youtube = []  # non-fatal: proceed without video sources
        youtube_error = str(e)
    else:
        youtube_error = None

    try:
        ocw = fetch_mit_ocw_materials(goal, max_results=req.max_ocw_results)
    except Exception:
        ocw = []

    try:
        kg = build_knowledge_graph(goal, wiki, youtube, ocw)
        validate_dag(kg)
    except InvalidGraphError as e:
        raise HTTPException(422, f"Generated graph failed DAG validation: {e}")
    except Exception as e:
        raise HTTPException(502, f"Failed to build knowledge graph: {e}")

    session_id = SessionStore.create(kg)

    return BuildPathResponse(
        session_id=session_id,
        goal=kg.goal,
        nodes=[n.model_dump() for n in kg.nodes],
        edges=[e.model_dump() for e in kg.edges],
        mermaid=_graph_to_mermaid(kg),
    )


@app.get("/graph/{session_id}")
def get_graph(session_id: str):
    try:
        session = SessionStore.get(session_id)
        progress = get_progress(session_id)
    except KeyError:
        raise HTTPException(404, "Unknown session_id")

    kg = session["kg"]
    return {
        "goal": kg.goal,
        "nodes": [n.model_dump() for n in kg.nodes],
        "edges": [e.model_dump() for e in kg.edges],
        "mermaid": _graph_to_mermaid(kg),
        "progress": progress,
    }


@app.get("/tutor/next/{session_id}")
def tutor_next(session_id: str):
    try:
        return get_lesson_and_quiz(session_id)
    except KeyError:
        raise HTTPException(404, "Unknown session_id")
    except Exception as e:
        raise HTTPException(502, f"Failed to generate lesson/quiz: {e}")


@app.post("/tutor/answer")
def tutor_answer(req: AnswerRequest):
    try:
        return submit_answers(req.session_id, req.node_id, req.user_answers)
    except KeyError as e:
        raise HTTPException(404, str(e))
    except Exception as e:
        raise HTTPException(502, f"Failed to grade answers: {e}")
