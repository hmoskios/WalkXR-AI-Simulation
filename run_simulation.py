
"""
run_simulation.py is the “orchestrator” script. The orchestrator does the following:
- Reads the run settings (walk ID + number of turns + persona id)
- Checks required environment variables are set (API keys, sheet id, service account path)
- Pulls the persona data from the "User Personas" Google Sheets tab
- Builds the initial LangGraph state
- Runs the LangGraph (graph.invoke(...))
- Extracts final_state["results"]
- Exports results to the "Simulation Results" Google Sheets tab
"""

from __future__ import annotations
from typing import Any, Dict
from datetime import datetime
import os, uuid
from graph import graph
from state import make_initial_state
from export import export_results_to_sheet
from persona_import import load_persona_from_sheet


# RUNNER INPUTS (EDIT THESE)
# -------------------------
WALK_ID = "play_now"  # choose one: "play_now", "big_joy", "diabetes", "veterans"
NUM_TURNS = 2  # choose any integer
PERSONA_ID = "maya_playnow"  # paste the persona ID from the "User Personas" Google Sheets tab


# Respond with an error message if an env var is missing
# ------------------------------------------------------
def _require_env(var_name: str) -> str:
    """
    Fetches a required environment variable and fails fast if it is missing.

    This helper is used to validate that secrets/config (e.g., GEMINI_API_KEY,
    SPREADSHEET_ID, GOOGLE_SERVICE_ACCOUNT_JSON) are present before running
    any expensive work (LLM calls, Google Sheets reads/writes).

    Args:
        var_name: Name of the environment variable to read.

    Returns:
        The environment variable value as a string.

    Raises:
        RuntimeError: If the environment variable is not set or is empty.
    """
    val = os.getenv(var_name)
    if not val:
        raise RuntimeError(f"Missing env var {var_name}.")
    return val


# Run the simulation for the chosen persona
# -----------------------------------------
def run_simulation(*, persona_id: str, walk_id: str, num_turns: int) -> Dict[str, Any]:
    """
    Runs a single WalkXR simulation for one persona and exports results to Google Sheets.

    High-level steps:
      1) Validate required environment variables.
      2) Load the persona record from the "User Personas" worksheet in Google Sheets.
      3) Build the initial LangGraph state (run_id, walk context, persona, counters).
      4) Invoke the LangGraph workflow to generate prompts, evaluate them, and simulate responses.
      5) Export the packaged results to the "Simulation Results" worksheet.

    Args:
        persona_id: Unique identifier for the persona (must exist in the User Personas sheet).
        walk_id: Walk type identifier used by the simulation (e.g., "play_now").
        num_turns: Number of simulated turns to run (must be >= 1).

    Returns: A results dictionary (final_state["results"]) containing:
        - run_id, walk_id, num_turns, persona_id, persona
        - pre_survey, post_survey
        - turns: list of per-turn records (prompt, rubric scores, strengths/weaknesses, persona_response)

    Raises:
        RuntimeError: If required env vars are missing, the persona cannot be loaded,
            the graph fails, or package_results did not produce final_state["results"].
    """
    # 0) Pull required env vars (Gemini API key, Google Sheet spreadsheet ID, Google Service Account JSON)
    _require_env("GEMINI_API_KEY")
    spreadsheet_id = _require_env("SPREADSHEET_ID")
    _require_env("GOOGLE_SERVICE_ACCOUNT_JSON")

    # 1) Load persona from the "User Personas" Google Sheet
    persona = load_persona_from_sheet(
        persona_id=persona_id,
        spreadsheet_id=spreadsheet_id,
        worksheet_name="User Personas",)

    # 2) Build initial state
    run_id = f"{datetime.now().strftime('%Y%m%d')}_{persona_id}_{uuid.uuid4().hex[:4]}"
    state = make_initial_state(
        run_id=run_id,
        walk_id=walk_id,
        num_turns=num_turns,
        persona=persona,
        persona_id=persona_id,)

    # 3) Run LangGraph to execute the node chain
    final_state = graph.invoke(state)

    # 4) Grab packaged results
    results = final_state.get("results")
    if not results:
        raise RuntimeError("No 'results' found in final_state. Did package_results run?")
    results["persona_id"] = persona_id # ensure persona_id is present in results for export

    # 5) Export results to Google Sheets
    export_results_to_sheet(results, spreadsheet_id=spreadsheet_id, worksheet_name="Simulation Results",)
    return results


# Main function
# -------------
def main() -> None:
    """
    Script entry point for running one simulation from configured constants.

    This function:
      - Calls run_simulation() using the module-level configuration
        (PERSONA_ID, WALK_ID, NUM_TURNS).
      - Prints a short terminal summary for quick verification.

    Returns:
        None

    Raises:
        RuntimeError: Propagates any errors raised by run_simulation().
    """

    # Confirm that simulation is running
    print(f"▶ Running simulation...\n")
    results = run_simulation(persona_id=PERSONA_ID, walk_id=WALK_ID, num_turns=NUM_TURNS)

    # Terminal summary
    print("✅ Simulation complete")
    print("   run_id:", results.get("run_id"))
    print("   walk_id:", results.get("walk_id"))
    print("   persona_id:", results.get("persona_id"))
    print("   num_turns:", results.get("num_turns"))
    print("   Exported to tab:", "Simulation Results")
    print("")

if __name__ == "__main__":
    main()
