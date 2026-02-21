
from __future__ import annotations
from typing import Any, Dict, List, Optional
import os
import gspread
from google.oauth2.service_account import Credentials


DEFAULT_WORKSHEET_NAME = "Simulation Results"
SERVICE_ACCOUNT_FILE = "service_account.json"
SCOPES = ["https://www.googleapis.com/auth/spreadsheets",]


# Formatting helpers
# ------------------
def format_persona_for_sheet(persona: dict, persona_id: str = "") -> str:
    """
    Formats persona information into a clean multi-line string for a Google Sheets cell.
    Includes the Persona ID and selected persona fields in a consistent bullet format.
    Missing fields are included as blank values so the output stays consistent.
    """
    # Map the internal dict keys to the labels that should population on in the cell
    field_order = [
        ("name", "Name"),
        ("age", "Age"),
        ("gender", "Gender"),
        ("location", "Location"),
        ("occupation", "Occupation"),
        ("cultural_background", "Cultural Background"),
        ("tech_comfort", "Tech Comfort"),
        ("social_disposition", "Social Disposition"),
        ("personality_traits", "Personality Traits"),
        ("reasons_for_joining", "Reason(s) for Joining the Walk"),]

    # Append the Persona ID + all other persona profile information
    lines = []
    lines.append(f"• Persona ID: {persona_id}")
    for key, label in field_order:
        value = persona.get(key, "")
        lines.append(f"• {label}: {value}")
    return "\n\n".join(lines)


def format_survey_for_sheet(survey_list: list) -> str:
    """
    Formats a list of survey responses into a readable multi-line block for one cell.

    Each item is rendered as:
      <question>
      <choice_letter>: <choice_text>
    """
    blocks = []
    for item in survey_list:
        question = item["prompt"]
        letter = item["choice_letter"]
        choice_text = item["choice_text"]
        blocks.append(f"{question}\n{letter}: {choice_text}")
    return "\n\n".join(blocks)


def format_scores(scores: dict) -> str:
    """
    Formats rubric scores into compact bullet list for Google Sheets cell.
    """
    return (
        f"• Relevance: {scores.get('relevance')}\n"
        f"• Emotional Safety: {scores.get('emotional_safety')}\n"
        f"• Clarity: {scores.get('clarity')}\n"
        f"• Forward Movement: {scores.get('forward_movement')}\n"
        f"• Behavioral Nudge: {scores.get('behavioral_nudge')}")


def format_rubric_evals_for_sheet(turn: Dict[str, Any]) -> str:
    """
    Formats a turn's rubric evaluation block for display inside a single cell.

    Output order:
      1) Score bullets
      2) Strengths (single bullet)
      3) Weaknesses (single bullet)
    """
    scores_text = format_scores(turn.get("scores", {}))
    strengths = (turn.get("strengths") or "").strip()
    weaknesses = (turn.get("weaknesses") or "").strip()

    parts = []
    if scores_text:
        parts.append(scores_text)
    if strengths:
        parts.append(f"• Strengths: " + strengths)
    if weaknesses:
        parts.append(f"• Weaknesses: " + weaknesses)

    return "\n".join(parts).strip()


def set_turn_column_widths(ws: gspread.Worksheet, base_cols: int, num_turns: int, width_px: int = 400) -> None:
    """
    Sets pixel width for the Turn columns (Turn 1..Turn N) in the results worksheet.

    Args:
        ws: Target worksheet to format.
        base_cols: Number of non-turn columns before Turn 1 (e.g., Run ID..Post Survey).
        num_turns: Number of turn columns to size.
        width_px: Pixel width to apply to each turn column.
    """
    requests = []

    # Google Sheets API uses 0-based column indices
    for i in range(num_turns):
        col_index = base_cols + i
        requests.append({
            "updateDimensionProperties": {
                "range": {
                    "sheetId": ws.id,
                    "dimension": "COLUMNS",
                    "startIndex": col_index,
                    "endIndex": col_index + 1,},
                "properties": {
                    "pixelSize": width_px},
                "fields": "pixelSize"}})

    if requests:
        ws.spreadsheet.batch_update({"requests": requests})


# Google Sheets helpers
# ---------------------
def get_gspread_client() -> gspread.Client:
    """
    Creates and returns an authenticated gspread client using a Google service account.
    This client can be used to open Google Sheets and read/write worksheets that the service account has access to.

    Returns:
        A gspread.Client instance authorized with the service account credentials.

    Raises:
        RuntimeError: If GOOGLE_SERVICE_ACCOUNT_JSON is missing or points to a file that does not exist.
    """
    json_path = os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON")
    if not json_path:
        raise RuntimeError("Missing GOOGLE_SERVICE_ACCOUNT_JSON env var (path to service account JSON).")
    if not os.path.exists(json_path):
        raise RuntimeError(f"Service account JSON not found at: {json_path}")

    # Define scope of what the program is allowed to do (edit spreadsheets and access file in Drive)
    scopes = ["https://www.googleapis.com/auth/spreadsheets", "https://www.googleapis.com/auth/drive",]
    
    # Read the JSON file
    creds = Credentials.from_service_account_file(json_path, scopes=scopes)
    
    # Returns a gspread.Client, which is the entry point to open and edit spreadsheet
    return gspread.authorize(creds)


def ensure_headers(ws: gspread.Worksheet, num_turns: int) -> None:
    """
    Ensures the results worksheet has the correct header row and enough Turn columns.

    Important:
        - Never shrinks the sheet (prevents deleting existing Turn columns).
        - Adds new Turn headers when num_turns exceeds existing columns.

    Header row:
      Run ID | Walk ID | Persona | Pre-Walk Survey | Post-Walk Survey | Turn 1 | ... | Turn N
    """
    base_headers = ["Run ID", "Walk ID", "Persona", "Pre-Walk Survey", "Post-Walk Survey"]

    # See which headers already exist in the spreadsheet
    existing = ws.row_values(1)

     # See which turn headers already exist in the spreadsheet
    existing_turns = max(0, len(existing) - len(base_headers))

    # Keep the maximum so we never delete columns
    max_turns = max(num_turns, existing_turns)
    turn_headers = [f"Turn {i}" for i in range(1, max_turns + 1)]
    headers = base_headers + turn_headers

    # Only resize if we need MORE columns than currently exist
    if ws.col_count < len(headers):
        ws.resize(rows=max(ws.row_count, 1), cols=len(headers))

    # Only update header row if it differs
    if existing != headers:
        ws.update("A1", [headers])


def next_empty_row(ws: gspread.Worksheet) -> int:
    """
    Returns the next empty row index by scanning column A (Run ID column).

    Assumes row 1 is headers. If column A has N non-empty cells, the next write row is N+1.
    """
    col_a = ws.col_values(1)  # pulls all nonempty rows in column A (including header)
    return len(col_a) + 1  # next run is appended in the next empty row


# Main export function
# --------------------
def export_results_to_sheet(
    results: Dict[str, Any],
    *,
    spreadsheet_id: Optional[str] = None,
    worksheet_name: str = DEFAULT_WORKSHEET_NAME,
) -> None:
    """
    Appends one simulation run to the results worksheet.

    Writes one row per run:
      - Metadata columns: Run ID, Walk ID, Persona, Pre Survey, Post Survey
      - Turn columns: one cell per turn, containing prompt + eval + response

    Also applies formatting:
      - Ensures headers exist and expands Turn columns when needed
      - Sets Turn column widths for readability
      - Enables wrap + top alignment on the appended row
    """
    # If the ID was passed in, use that; otherwise, try an environmental variable
    spreadsheet_id = spreadsheet_id or os.getenv("SPREADSHEET_ID")
    if not spreadsheet_id:
        raise RuntimeError("Missing spreadsheet_id (pass it in) or set SPREADSHEET_ID env var.")

    # Extract run data
    run_id = results.get("run_id", "")
    walk_id = results.get("walk_id", "")
    persona = results.get("persona", {})
    persona_id = results.get("persona_id") or persona.get("id") or ""
    pre_survey = results.get("pre_survey", [])
    post_survey = results.get("post_survey", [])
    turns: List[Dict[str, Any]] = results.get("turns", [])
    num_turns = int(results.get("num_turns") or len(turns))

    gc = get_gspread_client()  # authenticates
    sh = gc.open_by_key(spreadsheet_id)  # opens the spreadsheet

    # If tab exists, use it; if not, create it
    try:
        ws = sh.worksheet(worksheet_name)
    except gspread.WorksheetNotFound:
        ws = sh.add_worksheet(title=worksheet_name, rows=200, cols=20)

    # Guarantees all the necessary headers are present
    ensure_headers(ws, num_turns=num_turns)

    # Ensure turn columns are wide enough
    base_cols = 5  # Run ID, Walk ID, Persona, Pre, Post
    set_turn_column_widths(ws, base_cols=base_cols, num_turns=num_turns, width_px=500)

    # Build metadata row template
    total_cols = base_cols + num_turns

    # Preallocate empty cells for the row
    row_prompt = [""] * total_cols

    # Fill metadata in the first row
    row_prompt[0] = run_id
    row_prompt[1] = walk_id
    row_prompt[2] = format_persona_for_sheet(persona, persona_id=str(persona_id))
    row_prompt[3] = format_survey_for_sheet(pre_survey)
    row_prompt[4] = format_survey_for_sheet(post_survey)

    # Fill turn columns - column index for Turn 1 starts at base_cols
    for t in turns:
        idx = int(t.get("turn_index", 0))
        col = base_cols + idx
        if 0 <= idx < num_turns:
            prompt_text = (t.get("prompt") or "").strip()
            eval_text = format_rubric_evals_for_sheet(t)
            response_text = (t.get("persona_response") or "").strip()

            # ONE row per run: put everything for this turn in ONE cell
            divider = "\n\n" + "─" * 47 + "\n\n"  # horizontal separator
            row_prompt[col] = (
                "PROMPT:\n\n"
                + prompt_text
                + divider
                + "RUBRIC EVALUATION:\n\n"
                + eval_text
                + divider
                + "PERSONA RESPONSE:\n\n"
                + response_text
            ).strip()

    # Append the row in the spreadsheet
    start_row = next_empty_row(ws)
    ws.append_rows([row_prompt], value_input_option="RAW")

    # Wrap text so cells display nicely
    ws.format(
        f"A{start_row}:Z{start_row}",
        {"wrapStrategy": "WRAP", "verticalAlignment": "TOP"},)
