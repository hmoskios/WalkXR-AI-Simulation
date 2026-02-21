
from __future__ import annotations
from typing import Any, Dict, List, Optional
from typing_extensions import TypedDict
from walks import WalkId, WalkSpec, get_walk


# Define how we store conversation history
# -----------------------------------------
class Message(TypedDict):
    """
    One message in the simulation transcript.
    """
    role: str  # "agent" | "persona" | "system"
    content: str  # contains prompt/response from agent


# Define how we store pre-/post-walk survey responses
# ---------------------------------------------------
class SurveyResponse(TypedDict):
    """
    A single multiple-choice survey answer (pre- or post-walk).
    """
    prompt: str
    choice_letter: str  # A, B, C, or D
    choice_text: str


# Define how we store rubric scores
# ---------------------------------
class RubricScores(TypedDict):
    """
    Numeric rubric scores for evaluating a facilitator prompt. Each dimension is an integer 0–3.
    """
    relevance: int
    emotional_safety: int
    clarity: int
    forward_movement: int
    behavioral_nudge: int


# Define how we store the full rubric evaluation (scores + strengths/weaknesses)
# ------------------------------------------------------------------------------
class RubricEvaluation(TypedDict):
    """
    Full evaluation output for one prompt: scores plus qualitative notes.
    """
    scores: RubricScores
    strengths: str
    weaknesses: str


# Define how we store the data for each turn
# ------------------------------------------
class TurnRecord(TypedDict, total=False):  # total=False means not every key is required at all times
    """
    One turn of the simulation as stored in results/export.
    This matches what record_turn() produces and what export.py expects.
    """
    turn_index: int
    prompt: str
    scores: RubricScores
    strengths: str
    weaknesses: str
    persona_response: str


# Final packaged results
# ----------------------
class ResultsRecord(TypedDict, total=False):
    """
    Final packaged output for a single simulation run.
    """
    run_id: str
    walk_id: WalkId
    num_turns: int
    persona: Dict[str, Any]
    persona_id: str
    pre_survey: List[SurveyResponse]
    post_survey: List[SurveyResponse]
    turns: List[TurnRecord]


# Main state object
# -----------------
class SimulationState(TypedDict, total=False):
    """
    Shared state object passed between LangGraph nodes. Nodes read from this
    dict and return partial updates which LangGraph merges into the overall state.
    """
    # Initial inputs entered by whoever runs the simulation
    run_id: str
    walk_id: WalkId
    persona_id: str
    num_turns: int
    persona: Dict[str, Any]

    # Walk data (loaded from walks.py)
    walk: WalkSpec  # includes description, ritual_palette, survey_items

    # Dynamic items (changes each turn)
    turn_index: int
    transcript: List[Message]  # conversation history

    # Surveys
    pre_survey: List[SurveyResponse]
    post_survey: List[SurveyResponse]

    # Turn outputs (stores every prompt + eval + response, turn-by-turn)
    turns: List[TurnRecord]

    # Convenience shortcuts to easily access the most recent prompt/eval/response
    latest_agent_prompt: Optional[str]
    latest_evaluation: Optional[Dict[str, Any]]
    latest_persona_response: Optional[str]

    # Final packaged results
    results: Optional[ResultsRecord]


# Create state from runner inputs
# -------------------------------
def make_initial_state(
    *,
    run_id: str,
    walk_id: WalkId,
    persona_id: str,
    num_turns: int,
    persona: Dict[str, Any],
) -> SimulationState:
    """
    Create the initial SimulationState used to start a LangGraph run.

    Args:
        run_id: Unique identifier for the run (used in exports/logging).
        walk_id: Which walk definition to load from walks.py.
        persona_id: ID used to look up the persona in Google Sheets (for traceability).
        num_turns: Number of turn iterations to run in the graph loop.
        persona: Persona profile dict loaded from the Personas sheet.

    Returns:
        A dict containing initialized state fields for the simulation.
    """
    if num_turns <= 0:
        raise ValueError("num_turns must be >= 1")

    walk = get_walk(walk_id)

    return {
        "run_id": run_id,
        "walk_id": walk["id"],
        "persona_id": persona_id,
        "num_turns": num_turns,
        "persona": persona,
        "walk": walk,
        "turn_index": 0,
        "transcript": [],
        "pre_survey": [],
        "post_survey": [],
        "turns": [],
        "latest_agent_prompt": None,
        "latest_evaluation": None,
        "latest_persona_response": None,
        "results": None,
    }
