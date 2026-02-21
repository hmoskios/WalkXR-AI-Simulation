
from __future__ import annotations
from typing import Any, Dict, Optional
import os
import gspread
from google.oauth2.service_account import Credentials


DEFAULT_PERSONA_SHEET_NAME = "User Personas"


# Google Sheets helpers
# ---------------------
def get_gspread_client() -> gspread.Client:
    """
    Creates and returns an authenticated gspread client using a Google service account.

    Authentication is performed using a service account JSON key file whose path is
    provided via the GOOGLE_SERVICE_ACCOUNT_JSON environment variable.

    This client can be used to open Google Sheets and read/write worksheets that the
    service account has access to.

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


# Maps spreadsheet headers -> the persona dict keys defined in Python
# -------------------------------------------------------------------
HEADER_TO_PERSONA_KEY: Dict[str, str] = {
    "Name": "name",
    "Age": "age",
    "Gender": "gender",
    "Location": "location",
    "Occupation": "occupation",
    "Cultural Background": "cultural_background",
    "Tech Comfort": "tech_comfort",
    "Social Disposition": "social_disposition",
    "Personality Traits": "personality_traits",
    "Reason(s) for Joining the Walk": "reasons_for_joining",
}


# Main import function
# --------------------
def load_persona_from_sheet(
    *,
    persona_id: str,
    spreadsheet_id: Optional[str] = None,
    worksheet_name: str = DEFAULT_PERSONA_SHEET_NAME,
) -> Dict[str, Any]:
    """
    Loads a single persona record from a Google Sheets "User Personas" worksheet.

    The worksheet is expected to contain a header row with a column named exactly
    "Persona ID". This function searches the sheet for a row where "Persona ID"
    matches the provided persona_id, then builds a normalized persona dictionary
    using HEADER_TO_PERSONA_KEY.

    Args:
        persona_id: The persona identifier to look up.
        spreadsheet_id: The Google Sheets spreadsheet ID.
        worksheet_name: The worksheet/tab name containing personas ("User Personas").

    Returns: A persona dictionary suitable for passing into the simulation, containing keys like:
          - name, age, gender, location, occupation, cultural_background,
            tech_comfort, social_disposition, personality_traits, reasons_for_joining

    Raises:
        RuntimeError: If spreadsheet_id is missing, the worksheet does not exist, or no matching Persona ID is found.
        ValueError: If persona_id is empty after stripping whitespace.
    """
    # If the ID was passed in, use that; otherwise, try an environmental variable
    spreadsheet_id = spreadsheet_id or os.getenv("SPREADSHEET_ID")
    if not spreadsheet_id:
        raise RuntimeError("Missing spreadsheet_id (pass it in) or set SPREADSHEET_ID env var.")

    persona_id = persona_id.strip()
    if not persona_id:
        raise ValueError("persona_id cannot be empty.")

    gc = get_gspread_client()  # authenticates
    sh = gc.open_by_key(spreadsheet_id)  # opens the spreadsheet

    # Access the "User Persona" worksheet within the Google Sheets doc
    try:
        ws = sh.worksheet(worksheet_name)
    except gspread.WorksheetNotFound as e:
        raise RuntimeError(f"Worksheet '{worksheet_name}' not found in spreadsheet.") from e

    # Import the data for the chosen user persona
    rows = ws.get_all_records()  # row 1 = headers
    for row in rows:
        row_pid = str(row.get("Persona ID", "")).strip()
        if row_pid != persona_id:
            continue
        persona: Dict[str, Any] = {}

        # Build persona dict using mapping
        for header, persona_key in HEADER_TO_PERSONA_KEY.items():
            val = row.get(header)

            # Skip empty values
            if val is None:
                continue
            if isinstance(val, str) and not val.strip():
                continue

            # Normalize Age to int when possible
            if persona_key == "age":
                try:
                    # Sheets may return int, float, or string
                    if isinstance(val, (int, float)):
                        val = int(val)
                    elif isinstance(val, str):
                        val = int(float(val.strip()))
                except Exception:
                    # leave as-is if it can't be parsed cleanly
                    pass

            persona[persona_key] = val

        return persona

    raise RuntimeError(f"Persona ID '{persona_id}' not found in sheet '{worksheet_name}'.")
