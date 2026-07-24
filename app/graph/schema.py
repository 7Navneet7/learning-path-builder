"""
Pydantic models for the Prerequisite Knowledge Graph (Auto-HKG).
"""
from typing import List, Optional
from pydantic import BaseModel, Field, field_validator


class ConceptNode(BaseModel):
    id: str = Field(..., description="Short unique node id, e.g. 'c1'")
    title: str
    description: str
    difficulty: int = Field(..., ge=1, le=5, description="1=beginner ... 5=advanced")
    source_url: Optional[str] = None


class PrerequisiteEdge(BaseModel):
    source: str = Field(..., description="Prerequisite concept id")
    target: str = Field(..., description="Dependent concept id")
    relation: str = Field(default="prerequisite_for")

    @field_validator("relation")
    @classmethod
    def _relation_fixed(cls, v):
        return "prerequisite_for"


class KnowledgeGraph(BaseModel):
    goal: str
    nodes: List[ConceptNode]
    edges: List[PrerequisiteEdge]

    def node_ids(self) -> set:
        return {n.id for n in self.nodes}


class MasteryState(BaseModel):
    """Tracks a learner's progress through the graph."""
    session_id: str
    goal: str
    node_scores: dict = Field(default_factory=dict)   # node_id -> best score (0-1)
    node_status: dict = Field(default_factory=dict)   # node_id -> "locked"|"available"|"in_progress"|"mastered"
    current_node: Optional[str] = None
