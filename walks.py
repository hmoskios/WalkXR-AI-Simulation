
from __future__ import annotations
from typing import Dict, List, Literal, TypedDict


# WalkXR Names/IDs
# ----------------
WalkId = Literal["play_now", "diabetes", "big_joy", "veterans"]


# SurveyItem is the "blueprint" for each pre-/post-walk survey
# ------------------------------------------------------------
class SurveyItem(TypedDict):
    """
    One multiple-choice survey question used in both pre- and post-walk surveys.

    Fields:
        prompt: The question text.
        A-D: The four answer options shown to the persona.
    """
    prompt: str
    A: str
    B: str
    C: str
    D: str


# WalkSpec is the "blueprint" for each walk
# -----------------------------------------
class WalkSpec(TypedDict):
    """
    Definition for each unique WalkXR experience.

    Fields:
    - id: Stable identifier used by the runner/code.
    - display_name: Human-friendly label for UI or Google Sheets.
    - description: Core narrative/game description (what the walk is)
    - pillars: High-level goals/themes emphasized by the walk (used to guide prompt generation).
    - ritual_palette: Allowable activities/rituals the prompt agent can use.
    - survey_items: Pre-/post-walk survey prompts; each question has 4 options (A-D).
    """

    id: WalkId
    display_name: str
    description: str
    pillars: List[str]
    ritual_palette: List[str]
    survey_items: List[SurveyItem]


# Pre-/Post-Walk Surveys
# ----------------------
PLAY_NOW_SURVEY: List[SurveyItem] = [
    {
        "prompt": "Right now, I am closer to:",
        "A": "Guarded and bracing",
        "B": "Careful and contained",
        "C": "Engaged and steady",
        "D": "Open and exploratory",
    },
    {
        "prompt": "When I think about growth or development in this moment, I feel:",
        "A": "Resistant",
        "B": "Uncertain",
        "C": "Willing",
        "D": "Energized",
    },
    {
        "prompt": "In relation to others right now (team, peers, family, players), I feel:",
        "A": "Disconnected",
        "B": "Peripheral",
        "C": "Connected",
        "D": "Actively contributing",
    },
    {
        "prompt": "My internal state right now feels:",
        "A": "Tight or compressed",
        "B": "Tense but functional",
        "C": "Balanced",
        "D": "Fluid and adaptable",
    },
    {
        "prompt": "If invited to take one small step forward right now, I would feel:",
        "A": "Avoidant",
        "B": "Hesitant",
        "C": "Ready",
        "D": "Initiating",
    },
]

DIABETES_SURVEY: List[SurveyItem] = [
    {
        "prompt": "Right now, when I think about health-related decisions, I feel:",
        "A": "Overwhelmed",
        "B": "Cautious",
        "C": "Capable",
        "D": "Empowered",
    },
    {
        "prompt": "My relationship to uncertainty in this moment feels:",
        "A": "Threatening",
        "B": "Stressful",
        "C": "Manageable",
        "D": "Informative",
    },
    {
        "prompt": "In this moment, I feel closer to:",
        "A": "Self-critical",
        "B": "Self-protective",
        "C": "Self-supportive",
        "D": "Self-trusting",
    },
    {
        "prompt": "When I imagine making one small supportive choice today, I feel:",
        "A": "Resistant",
        "B": "Doubtful",
        "C": "Willing",
        "D": "Motivated",
    },
    {
        "prompt": "My internal tone toward myself right now is:",
        "A": "Harsh",
        "B": "Neutral",
        "C": "Encouraging",
        "D": "Compassionate",
    },
]

BIG_JOY_SURVEY: List[SurveyItem] = [
    {
        "prompt": "Right now, my attention feels:",
        "A": "Narrow",
        "B": "Functional",
        "C": "Open",
        "D": "Expansive",
    },
    {
        "prompt": "When I notice something positive in this moment, I feel:",
        "A": "Dismissive",
        "B": "Briefly aware",
        "C": "Interested",
        "D": "Eager to share or build on it",
    },
    {
        "prompt": "My orientation toward others right now feels:",
        "A": "Withdrawn",
        "B": "Neutral",
        "C": "Warm",
        "D": "Generative",
    },
    {
        "prompt": "In this moment, I am closer to:",
        "A": "Going through the motions",
        "B": "Getting by",
        "C": "Engaging",
        "D": "Contributing",
    },
    {
        "prompt": "If invited to do one small joyful action right now, I would feel:",
        "A": "Resistant",
        "B": "Unsure",
        "C": "Open",
        "D": "Activated",
    },
]

VETERANS_SURVEY: List[SurveyItem] = [
    {
        "prompt": "Right now, when I notice tension in myself, I feel:",
        "A": "On guard",
        "B": "Alert and contained",
        "C": "Aware and steady",
        "D": "Grounded and responsive",
    },
    {
        "prompt": "In this moment, I am closer to:",
        "A": "Control-focused",
        "B": "Self-protective",
        "C": "Communicative",
        "D": "Connection-oriented",
    },
    {
        "prompt": "If faced with a difficult interaction right now, I would feel:",
        "A": "Defensive",
        "B": "Guarded",
        "C": "Measured",
        "D": "Open",
    },
    {
        "prompt": "My internal voice right now feels more:",
        "A": "Commanding",
        "B": "Critical",
        "C": "Reflective",
        "D": "Integrative",
    },
    {
        "prompt": "In this moment, I feel:",
        "A": "Isolated",
        "B": "Independent",
        "C": "Connected",
        "D": "Relational",
    },
]


# Walk Descriptions
# -----------------
WALKS: Dict[WalkId, WalkSpec] = {
    "play_now": {
        "id": "play_now",
        "display_name": "PlayNow",
        "description": (
            "WalkXR: PlayNow is an immersive game and digital coaching platform that helps "
            "players, teams, coaches, organizations, and parents thrive by combining mental "
            "performance, athletic training, social-emotional learning (SEL), emotional regulation "
            "practices (ERPs), and interactive reflection practices. Participants receive personalized "
            "playbooks, access to interactive experiences, and data-driven insight dashboards to "
            "unlock their full potential. An evolving digital zine guides each week’s journey: "
            "- Build Your Avatar & Story"
            "- Goal Check-In"
            "- Academic & Athletic Goals"
            "- Emotional Reg Practices (breath, hum, art)"
            "- Prosocial Activities"
            "- Creative Rituals (journaling, art, zine, map-making)"
        ),
        "pillars": [
            "mental performance",
            "athletic training",
            "social-emotional learning (SEL)",
            "emotional regulation",
            "reflection",
            "prosocial connection",
            "creative rituals",
        ],
        "ritual_palette": [
            "avatar/story-building (identity + values)",
            "goal check-ins (athletic + academic)",
            "micro-challenges (small wins, momentum)",
            "regulation resets (brief breath/hum/grounding)",
            "team/peer prompts (support, encouragement, sharing)",
            "creative artifact-making (journaling, zine, map-making)",
        ],
        "survey_items": PLAY_NOW_SURVEY,
    },
    "diabetes": {
        "id": "diabetes",
        "display_name": "Diabetes",
        "description": (
            "Living with or supporting someone with diabetes can be more than just managing blood sugar—"
            "it can affect how you see yourself, your body, your choices, and your future. WalkXR Diabetes "
            "offers a lighthearted, informative, and empowering way to explore diabetes knowledge, challenge "
            "common myths, and build confidence in everyday choices. Whether you're newly diagnosed, supporting "
            "a loved one, or just curious, this experience helps you level up your awareness and emotional "
            "connection to diabetes in a way that’s fun, affirming, and judgment-free. WalkXR Diabetes infuses "
            "behavioral health education with play, humor, and self-reflection. Quiz format boosts engagement "
            "and helps surface hidden gaps in understanding. Optional scoring or badge system reinforces growth. "
            "Well-suited for both solo use and community adaptation."
        ),
        "pillars": [
            "health education",
            "myth-busting",
            "confidence building",
            "behavioral nudges",
            "humor/play",
            "reflection",
        ],
        "ritual_palette": [
            "quiz prompts (myth vs. fact, choice questions)",
            "confidence-building reframes (small steps, self-trust)",
            "micro-habit planning (tiny doable action)",
            "body/emotion check-ins (non-judgmental)",
            "badge/scoring moments (celebrate learning)",
            "supporter perspective prompts (caregiver empathy, teamwork)",
        ],
        "survey_items": DIABETES_SURVEY,
    },
    "big_joy": {
        "id": "big_joy",
        "display_name": "Big Joy",
        "description": (
            "Big Joy is a hero’s journey of joy—every small act adds a spark to your lantern, showing "
            "that joy is not found in a single moment but built through connection, gratitude, and awe. "
            "Together, these sparks transform your inner flame into a beacon of collective light. In this game, "
            "players incorporate the 7 microacts of Big Joy. This includes:"
            "(1) Celebrating Another’s Joy: Share in someone else’s joy and be happy for them."
            "(2) Shifting Perspective: Think about a difficult situation from a different perspective."
            "(3) Doing Something Kind: Perform an act of kindness for someone else."
            "(4) Tuning into What Matters: Bring to mind the areas of your life that matter most."
            "(5) Making a Gratitude List: Write down three things you feel grateful for today."
            "(6) Dwelling in Awe: Notice and appreciate the wonders of the world around you."
            "(7) Being a Force for Good: Do something to advance a cause you care about."
        ),
        "pillars": [
            "micro-acts",
            "gratitude",
            "awe",
            "kindness",
            "perspective shift",
            "connection",
            "collective light",
        ],
        "ritual_palette": [
            "micro-act selection (choose a joy action)",
            "gratitude capture (short list, one line)",
            "awe noticing (sensory attention, wonder)",
            "kindness planning (small doable outreach)",
            "perspective shift prompt (reframe a challenge)",
            "celebration/sharing (collect sparks, share takeaway)",
        ],
        "survey_items": BIG_JOY_SURVEY,
    },
    "veterans": {
        "id": "veterans",
        "display_name": "Veterans",
        "description": (
            "The Veterans walk is a guided journey of transition — from the internal “Command Voice” of survival "
            "and control to connection, trust, and relational strength. It honors the strengths forged in service "
            "while helping veterans adapt those strengths for civilian life. Through immersive scenarios and peer "
            "practice, participants learn to recognize old defense patterns and choose new tools rooted in awareness, "
            "vulnerability, and communication. In this experience, veterans move through four stages: "
            "- Trigger: User is faced with a situation that activates their military-conditioned “Command Voice."
            "- Shared Space: User navigates a familiar environment (like a VA waiting room), designed to test social anxiety and environmental triggers."
            "- Pivot: Choose between the “Old Tool” (defensive survival habits) and the “New Tool” (connection-based communication)."
            "- Resolution: User practices peer-to-peer dialogue in a guided dyad to reinforce trust, presence, and authentic connection."
        ),
        "pillars": [
            "transition",
            "trigger awareness",
            "old tool vs new tool",
            "communication",
            "trust",
            "peer connection",
        ],
        "ritual_palette": [
            "scenario immersion (trigger + environment)",
            "choice point (old tool vs new tool)",
            "grounding/pause (before response)",
            "communication practice (I-statements, repair, boundaries)",
            "guided dyad reflection (peer-to-peer dialogue)",
            "meaning-making (strengths carried forward)",
        ],
        "survey_items": VETERANS_SURVEY,
    },
}


# Function that loads the corrrect walk information
# -------------------------------------------------
def get_walk(walk_id: str) -> WalkSpec:
    """
    Loads the correct walk description, pre-/post-walk surveys, and rituals.
    Acceptable walk_id options: play_now, diabetes, big_joy, veterans.
    """
    key = walk_id.strip().lower()
    if key not in WALKS:
        available = ", ".join(sorted(WALKS.keys()))
        raise ValueError(f"Unknown walk_id='{walk_id}'. Available: {available}")
    return WALKS[key]  # type: ignore[return-value]


# Function that returns export-friendly record of pre-/post-walk surveys
# ----------------------------------------------------------------------
def map_survey_choice(item: SurveyItem, choice_letter: str) -> Dict[str, str]:
    """
    Converts persona's A/B/C/D answer to pre-/post-walk survey into a structured, export-friendly record.

    Args:
        item: Survey question blueprint containing prompt and A–D option text.
        choice_letter: Persona's selected option letter ("A", "B", "C", or "D").

    Returns:
        A dict with the original prompt, choice letter, and the option text:
        {"prompt": str, "choice_letter": str, "choice_text": str}

    Raises:
        ValueError: If choice_letter is not one of A/B/C/D.
    """
    letter = choice_letter.strip().upper()
    if letter not in ("A", "B", "C", "D"):
        raise ValueError(f"Survey choice must be one of A/B/C/D, got: {choice_letter!r}")

    choice_text = item[letter]  # type: ignore[index]

    return {
        "prompt": item["prompt"],
        "choice_letter": letter,
        "choice_text": choice_text,
    }
