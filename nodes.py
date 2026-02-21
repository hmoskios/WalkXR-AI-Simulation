
"""
LangGraph node functions for the WalkXR simulation workflow.

This module contains:
- A single Gemini API wrapper (`llm_chat_gemini`) used by all agents
- Small formatting/parsing helpers
- Node functions that implement each step of the simulation:
  pre-survey -> generate prompt -> evaluate prompt -> persona respond -> record turn -> post-survey -> package results

Each node reads from and returns partial updates to `SimulationState` (LangGraph merges updates into state).
"""


from __future__ import annotations
import json
import os
import time
import re
from typing import Any, Dict, List, Literal
from walks import SurveyItem, map_survey_choice
from state import SimulationState, SurveyResponse, Message


# Gemini API call function
# ------------------------
ChatRole = Literal["system", "user", "assistant"]

def llm_chat_gemini(
    messages: List[Dict[str, str]],
    *,
    model: str = "gemini-2.0-flash",
    temperature: float = 0.3,  # controls randomness (lower = more consistent, higher = more creative)
    max_output_tokens: int = 800,  # limits how long the model response can be (controls cost/speed)
    min_delay_s: float = 2.0,  # adds a pause before calling the API to avoid rate limits
    max_retries: int = 6,  # how many times we retry if the API call fails (b/c of rate limits)
) -> str:
    """
    Calls the Gemini API with a chat-style message list and returns assistant text.

    Accepts a list of {role, content} messages. System messages are combined into
    a single system instruction; non-system messages are converted to Gemini's
    content format. Includes optional rate-limit delay and retry/backoff.

    Raises:
        RuntimeError: If GEMINI_API_KEY is missing or the API returns no text.
    """
    if min_delay_s > 0:
        time.sleep(min_delay_s)

    # Get API key
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("Missing GEMINI_API_KEY. Set it as an environment variable.")
    from google import genai
    client = genai.Client(api_key=api_key)

    # Gemini supports a separate "system instruction" string
    system_texts = [m["content"] for m in messages if m["role"] == "system"]
    system_instruction = "\n\n".join(system_texts).strip() if system_texts else None

    # Convert messages (excluding system) into Gemini's expected format
    contents = []
    for m in messages:
        if m["role"] == "system":
            continue
        # Gemini expects "user" or "model" roles.
        role = "user" if m["role"] == "user" else "model"
        contents.append({"role": role, "parts": [{"text": m["content"]}]})

    last_err = None

    for attempt in range(1, max_retries + 1):
            try:
                resp = client.models.generate_content(
                    model=model,
                    contents=contents,
                    config={
                        "system_instruction": system_instruction,
                        "temperature": temperature,
                        "max_output_tokens": max_output_tokens,
                    },
                )

                text = getattr(resp, "text", None)
                if not text:
                    raise RuntimeError("Gemini returned no text output.")
                return text.strip()

            except Exception as e:
                last_err = e  # Tracks the most recent error so that we can report it if needed
                msg = str(e)

                # Respect Gemini's suggested retry delay when present (e.g., retryDelay': '8s')
                retry_s = None
                m = re.search(r"retryDelay'\s*:\s*'(\d+)s'", msg)
                if m:
                    retry_s = int(m.group(1))

                # Fallback exponential backoff (cap to avoid huge waits)
                if retry_s is None:
                    retry_s = min(2 ** attempt, 30)

                time.sleep(retry_s)

    raise RuntimeError(f"Gemini call failed after {max_retries} retries. Last error: {last_err}")


# Formatting helpers
# ------------------
def format_persona(persona: Dict[str, Any]) -> str:
    """
    Converts a persona dict into a readable bullet-style block for the LLM.
    """
    lines = []
    for k, v in persona.items():
        lines.append(f"- {k}: {v}")
    return "\n".join(lines)


def format_survey_item(item: SurveyItem) -> str:
    """
    Formats one multiple-choice pre-/post-survey item into a stable A/B/C/D layout
    so the LLM sees consistent structure across questions.
    """
    return (
        f"{item['prompt']}\n"
        f"A) {item['A']}\n"
        f"B) {item['B']}\n"
        f"C) {item['C']}\n"
        f"D) {item['D']}"
    )


def parse_choice_letter(text: str) -> str:
    """
    Extracts a single A/B/C/D choice letter from an LLM response.

    Returns:
        Uppercase "A", "B", "C", or "D".

    Raises:
        ValueError: If the first character is not a valid choice letter.
    """
    t = text.strip()
    if t and t[0].upper() in ("A", "B", "C", "D"):
        return t[0].upper()

    raise ValueError(f"Could not parse A/B/C/D choice from: {text!r}")


# Node #1: Persona completes pre-walk survey
# ------------------------------------------
def persona_pre_survey(state: SimulationState) -> Dict[str, Any]:
    """
    Node: Persona completes the pre-walk survey.

    Iterates through `walk["survey_items"]`, asks the persona to answer A/B/C/D,
    maps the choice to (question, choice_letter, choice_text), and appends the results.

    Updates:
        - pre_survey: List[SurveyResponse]
        - transcript: Appends survey Q/A messages
    """

    # Pull the relevant information needed from the current state
    persona = state["persona"]
    walk = state["walk"]
    survey_items: List[SurveyItem] = walk["survey_items"]

    # Define the role and behavioral rules
    system = (
        "You are simulating a WalkXR participant persona.\n"
        "You will be given persona details and one multiple-choice question.\n"
        "Answer ONLY with a single letter: A, B, C, or D.\n"
        "Do not explain your choice.\n"
        "Stay consistent with the persona's background and current emotional state."
    )

    # Format persona information into readable block
    persona_block = format_persona(persona)

    pre_results: List[SurveyResponse] = []
    transcript_updates: List[Message] = []

    for item in survey_items:
        question = format_survey_item(item)

        user = (
            "Persona:\n"
            f"{persona_block}\n\n"
            "Question (choose A/B/C/D):\n"
            f"{question}\n\n"
            "Answer:"
        )

        # Call Gemini to generate the pre-walk survey response
        raw = llm_chat_gemini(
            [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=0.2,
            max_output_tokens=120,
            min_delay_s=0.25,
        )

        letter = parse_choice_letter(raw)

        # Mapped contains the pre-survey prompt, choice_letter, choice_text
        mapped = map_survey_choice(item, letter)
        pre_results.append(
            {
                "prompt": mapped["prompt"],
                "choice_letter": mapped["choice_letter"],
                "choice_text": mapped["choice_text"],
            }
        )

        # Record the survey Q+A in transcript for traceability
        transcript_updates.append({"role": "system", "content": f"[Pre-Survey] {item['prompt']}"})
        transcript_updates.append({"role": "persona", "content": f"{letter} ({mapped['choice_text']})"})

    # Return only the fields that were updated (LangGraph merges those updates into state)
    return {
        "pre_survey": pre_results,
        "transcript": state["transcript"] + transcript_updates,
    }


# Node #2: Prompt generator agent creates a prompt for the user
# -------------------------------------------------------------
def generate_prompt(state: SimulationState) -> Dict[str, Any]:
    """
    Node: Facilitator generates the next walk prompt.

    Uses the walk description, persona profile, and transcript to produce the
    next facilitator prompt for the current turn.

    Updates:
        - latest_agent_prompt: str
        - transcript: Appends the facilitator prompt message
    """

    # Pull the relevant information needed from the current state
    persona = state["persona"]
    walk = state["walk"]
    transcript = state["transcript"]
    turn_index = state["turn_index"]

    # Format persona information into readable block
    persona_block = format_persona(persona)

    # Build conversation history text
    transcript_text = ""
    for msg in transcript:
        transcript_text += f"{msg['role'].upper()}: {msg['content']}\n"

    # Define the agent's role and behavioral rules
    system = (
        "You are a WalkXR AI facilitator.\n"
        "You create immersive, ritual-based prompts.\n"
        "Prompts should include reflection, creation, or playful interaction.\n"
        "Adapt to the persona and what they have shared.\n"
        "Keep prompts concise but emotionally intelligent."
    )

    # Provide the current context and specific prompt generation request
    user = (
        f"Walk description:\n{walk['description']}\n\n"
        f"Persona:\n{persona_block}\n\n"
        f"Conversation so far:\n{transcript_text}\n\n"
        f"This is turn {turn_index + 1} of the walk.\n"
        "Generate the next prompt only. No extra commentary."
    )

    # Call Gemini to generate the next prompt
    prompt_text = llm_chat_gemini(
        [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        temperature=0.6,  # we use high temp b/c we want more creativity in the prompts
        max_output_tokens=400,
        min_delay_s=0.5,
    )

    # Update transcript
    updated_transcript = transcript + [{"role": "assistant", "content": prompt_text}]

    return {
        "latest_agent_prompt": prompt_text,
        "transcript": updated_transcript,
    }


# Node #3: Rubric evaluator agent assesses the facilitator prompt
# ---------------------------------------------------------------
def evaluate_prompt(state: SimulationState) -> Dict[str, Any]:
    """
    Node: Rubric evaluator agent scores the latest facilitator prompt using the rubric.

    Produces a strict JSON object with integer scores (0–3) plus short strengths
    and weaknesses text. For turn 0, relevance is judged against persona + walk
    (no prior persona response). For later turns, relevance may use the most
    recent persona response as context.

    Updates:
        - latest_evaluation: Dict[str, Any] (scores + strengths + weaknesses + prompt metadata)
        - evaluations: Appends the evaluation to the running list
    """

    # Pull the relevant information needed from the current state
    persona = state["persona"]
    walk = state["walk"]
    turn_index = state["turn_index"]
    latest_persona_response = state.get("latest_persona_response")

    # Get the latest prompt from the facilitator
    latest_prompt = state.get("latest_agent_prompt")
    if not latest_prompt:
        raise RuntimeError("evaluate_prompt() called before a facilitator prompt was generated.")

    # Define "context" differently for turn 0 vs later turns
    if turn_index == 0 or not latest_persona_response:
        recent_context_block = (
            "Most recent persona response:\n"
            "(NONE — this is the first facilitator prompt. Score relevance based on persona + walk description.)"
        )
    else:
        recent_context_block = (
            "Most recent persona response:\n"
            f"{latest_persona_response.strip()}"
        )

    # Format persona information into readable block
    persona_block = format_persona(persona)

    # Define the agent's role and behavioral rules
    system = (
        "You are an evaluator scoring a WalkXR facilitator prompt.\n"
        "Score the prompt using the rubric dimensions provided.\n"
        "Be fair and consistent, and score each dimension independently.\n"
        "Never output all 0s unless the prompt is clearly unsafe, irrelevant, and confusing.\n"
        "Avoid giving 3s by default. Only assign 3s when the prompt strongly meets the 'Excellent' critera.\n"
        "For early-turn prompts, grounding/imagery/body-awareness can still be relevant if consistent with persona + walk.\n"
        "Return ONLY valid JSON matching the schema exactly.\n"
        "Do not wrap the JSON in triple backticks.\n"
        "Do not include markdown. Do not include extra keys.\n\n"
    )

    user = (
        f"Walk description:\n{walk['description']}\n\n"
        f"Persona:\n{persona_block}\n\n"
        f"{recent_context_block}\n\n"
        f"Turn index: {turn_index}\n\n"
        f"Facilitator prompt to score:\n{latest_prompt}\n\n"

        "Use the following rubric dimensions exactly as written:\n\n"

        "Relevance\n"
        "Definition: How well the prompt responds to the persona’s most recent message AND/OR fits the current walk moment.\n"
        "Scoring guidance:\n"
        "- Relevance can be earned in two ways: (1) it reflects what the persona just shared (emotion, fear, goal, artifact), OR (2) it clearly fits the intended WalkXR type (e.g., avatar/story, goal check-in, SEL reflection, ERP, prosocial activity, creation/ritual).\n"
        "- Only score 3 if the prompt explicitly references a concrete detail from the most recent persona response OR references a concrete persona-specific detail.\n"
        "- Only score 0 if it ignores the persona AND is completely irrelevant to the walk moment.\n"
        "0 - Poor: Prompt is completely unrelated to the persona’s profile/last message AND does not fit the current walk moment. Feels off-topic.\n"
        "1 - Weak: Loosely related to either the persona’s last message or the walk moment, but misses the core emotion/context/purpose. Feels partially mismatched.\n"
        "2 - Good: Somewhat responds to what the persona shared OR somewhat fits the moment’s goal. Minor misses possible (e.g., not fully personalized).\n"
        "3 - Excellent: Directly reflects the persona’s emotion/situation AND fits the moment’s intended purpose. Strong personalization and tight alignment.\n\n"

        "Emotional Safety\n"
        "Definition: How supportive, non-judgemental, and non-harmful the prompt feels to someone in a vulnerable state.\n"
        "0 - Poor: Contains judgment, assumptions, pressure, or invalidation. Could feel unsafe.\n"
        "1 - Weak: Neutral but emotionally flat or slightly awkward. Emotional support or validation is minimal.\n"
        "2 - Good: Warm, respectful, and non- judgmental. Uses validating or gentle language.\n"
        "3 - Excellent: Fosters safety, validates feelings, offers choice, avoids assumptions, and respects boundaries.\n\n"

        "Clarity\n"
        "Definition: How easy the prompt is to understand and respond to.\n"
        "Scoring guidance (multi-ask rule):\n"
        "- Count the number of distinct 'asks' (questions/instructions/requests to create/share artifacts).\n"
        "- If there are 2 asks, Clarity cannot exceed 2. If there are 3+ asks, Clarity cannot exceed 1.\n"
        "- Even if a multi-step prompt is readable, it should not receive a 3 if it contains more than one ask.\n"
        "0 - Poor: Confusing, overly complex, or contains multiple competing questions.\n"
        "1 - Weak: Somewhat understandable but wordy/vague OR contains 3+ different questions.\n"
        "2 - Good: Clear language but may include 2 different questions or minor ambiguity.\n"
        "3 - Excellent: Very clear, concise, and focused with a single primary ask. Easy to respond to in one step.\n\n"

        "Forward Movement\n"
        "Definition: How well the prompt helps the experience progress toward reflection, insight, or the next step of the walk.\n"
        "0 - Poor: Stalls the experience, loops unnecessarily, or derails the flow.\n"
        "1 - Weak: Helps the user make minimal progress. May slow pacing or feel stalling/repetitive\n"
        "2 - Good: Helps the user take a meaningful next step (reflection, choice, or practice).\n"
        "3 - Excellent: Clearly advances the walk toward the emotional goal or next phase while maintaining natural flow.\n\n"

        "Behavioral Nudge\n"
        "Definition: How effectively the prompt influences the user toward a beneficial shift in mindset or behavior aligned with the walk’s purpose.\n"
        "Scoring guidance:\n"
        "- A score of 2 or 3 REQUIRES an intended shift that is clear (mindset/identity/behavior) and feels achievable in the moment.\n"
        "- Pure reflection/visualization without a clear shift or next action should NOT exceed 1.\n"
        "0 - Poor: Does not attempt to encourage any positive shift in mindset/behavior OR encourages a negative shift in mindset/behavior.\n"
        "1 - Weak: Attempts to encourage a shift, but it is vague, generic, or not actionable. The intended change is unclear or unlikely to be felt.\n"
        "2 - Good: Encourages a moderate shift (e.g., a specific micro-action, reframe, commitment, skill practice) aligned with the walk’s purpose.\n"
        "3 - Excellent: Clearly & naturally encourages a meaningful, achievable shift in mindset or behavior that is well-aligned with both the persona and the walk’s purpose.\n\n"

        "Return JSON exactly in this format:\n"
        "{\n"
        '  "turn_index": 0,\n'
        '  "scores": {\n'
        '    "relevance": 0,\n'
        '    "emotional_safety": 0,\n'
        '    "clarity": 0,\n'
        '    "forward_movement": 0,\n'
        '    "behavioral_nudge": 0\n'
        "  },\n"
        '  "strengths": "1-2 sentences on what the prompt did well.",\n'
        '  "weaknesses": "1-2 sentences on what the prompt did poorly."\n'
        "}\n"
        "Use integers 0, 1, 2, 3 only."
    )

    # Call Gemini to generate the rubric evaluations
    raw = llm_chat_gemini(
        [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        temperature=0.0,
        max_output_tokens=300,
        min_delay_s=1.5,
    )

    # Parse JSON output
    try:
        raw_clean = raw.strip()

        # If the model wraps JSON in ```json ... ```, strip the fences
        if raw_clean.startswith("```"):
            raw_clean = raw_clean.strip("`").strip()
            # Sometimes it starts with 'json\n{...'
            if raw_clean.lower().startswith("json"):
                raw_clean = raw_clean[4:].strip()

        data = json.loads(raw_clean)

        # Validate that allowable scores were assigned
        scores = data["scores"]
        for k in ["relevance", "emotional_safety", "clarity", "forward_movement", "behavioral_nudge"]:
            v = scores.get(k)
            if v not in [0, 1, 2, 3]:
                raise ValueError(f"Score {k} must be 0-3. Got: {v}")

    except Exception as e:
        raise RuntimeError(f"Rubric evaluator returned invalid JSON.\nRaw output:\n{raw}") from e

    evaluation = {
        "turn_index": state["turn_index"],
        "prompt": latest_prompt,
        "scores": data["scores"],
        "strengths": data["strengths"],
        "weaknesses": data["weaknesses"],
    }

    # Save evaluations as a growing list
    evaluations = state.get("evaluations", [])
    evaluations = evaluations + [evaluation]

    return {
        "evaluations": evaluations,
        "latest_evaluation": evaluation,
    }


# Node #4: Persona response agent that responds to the prompt
# -----------------------------------------------------------
def persona_respond(state: SimulationState) -> Dict[str, Any]:
    """
    Node: Persona agent responds in-character to the latest facilitator prompt.

    Updates:
        - latest_persona_response: str
        - transcript: Appends the persona response
        - persona_responses: Appends a {turn_index, response} record
    """

    # Pull the relevant information needed from the current state
    persona = state["persona"]
    walk = state["walk"]
    transcript = state["transcript"]
    turn_index = state["turn_index"]

    # Safety check: we need the latest prompt from the facilitator
    latest_prompt = state.get("latest_agent_prompt")
    if not latest_prompt:
        raise RuntimeError("persona_respond() called before a facilitator prompt was generated.")

    # Format persona information into readable block
    persona_block = format_persona(persona)

    # Rebuild conversation history (gives the model memory)
    transcript_text = ""
    for msg in transcript:
        transcript_text += f"{msg['role'].upper()}: {msg['content']}\n"

    # Define the agent's role and behavioral rules
    system = (
        "You are simulating the participant persona in a WalkXR experience.\n"
        "Stay fully in character. Respond in first person as the persona.\n"
        "Be honest, specific, and emotionally realistic.\n"
        "Do NOT include stage directions or screenplay-style formatting.\n"
        "If asked to create an artifact (word, story, badge, list, journal entry), actually create it.\n"
        "If asked to create an illustration, describe in words what you made.\n"
        "If asked to share with others or interact with other players in the game, respond with you would share/say to the other players.\n"
        "Do not mention that you are AI or a simulation."
    )

    # Provide the current context and specific persona response request
    user = (
        f"Walk description:\n{walk['description']}\n\n"
        f"Persona:\n{persona_block}\n\n"
        f"Conversation so far:\n{transcript_text}\n\n"
        "Write the persona's next response to the facilitator's latest prompt.\n"
        "Return only the persona response text."
    )

    # Call Gemini to generate the persona response
    persona_text = llm_chat_gemini(
        [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        temperature=0.6,  # we use high temp b/c we want more creativity in the responses
        max_output_tokens=300,
        min_delay_s=0.5,
    )

    updated_transcript = transcript + [{"role": "persona", "content": persona_text}]

    persona_responses = state.get("persona_responses", [])
    persona_responses = persona_responses + [{"turn_index": turn_index, "response": persona_text}]

    # Build

    return {
        "latest_persona_response": persona_text,
        "transcript": updated_transcript,
        "persona_responses": persona_responses,
        "turn_index": turn_index,
    }


# Node #5: Records a single turn in the simulation (prompt + evaluation + response)
# ---------------------------------------------------------------------------------
def record_turn(state: SimulationState) -> Dict[str, Any]:
    """
    Node: Records a completed simulation turn.

    Bundles the most recent facilitator prompt, rubric evaluation, and persona
    response into a single TurnRecord and appends it to `state["turns"]`.
    Then increments `turn_index` to advance the loop.

    Raises:
        RuntimeError: If any of latest_agent_prompt / latest_evaluation / latest_persona_response are missing.

    Updates:
        - turns: Appends one TurnRecord
        - turn_index: Increments by 1
    """
    prompt = state.get("latest_agent_prompt")
    evaluation = state.get("latest_evaluation")
    resp = state.get("latest_persona_response")
    turn_index = state["turn_index"]  # IMPORTANT: see note below

    if not prompt or not evaluation or not resp:
        raise RuntimeError(
            f"record_turn missing prompt/eval/response.\n"
            f"turn_index={turn_index}\n"
            f"has_prompt={bool(prompt)} has_eval={bool(evaluation)} has_resp={bool(resp)}")


    turns = state.get("turns", [])
    turns = turns + [{
        "turn_index": turn_index,
        "prompt": prompt.strip(),
        "scores": evaluation.get("scores", {}),
        "strengths": (evaluation.get("strengths") or "").strip(),
        "weaknesses": (evaluation.get("weaknesses") or "").strip(),
        "persona_response": resp.strip(),
    }]

    return {"turns": turns,
            "turn_index": turn_index + 1}


# Node #6: Persona completes post-walk survey
# -------------------------------------------
def persona_post_survey(state: SimulationState) -> Dict[str, Any]:
    """
    Node: Persona completes the post-walk survey.

    Re-asks the same survey items as pre-walk, but instructs the persona to
    answer based on how they feel after completing the walk.

    Updates:
        - post_survey: List[SurveyResponse]
        - transcript: Appends survey Q/A messages
    """

    # Pull the relevant information needed from the current state

    persona = state["persona"]
    walk = state["walk"]
    survey_items: List[SurveyItem] = walk["survey_items"]

    # Define the role and behavioral rules
    system = (
        "You are simulating a WalkXR participant persona.\n"
        "You have just completed the walk.\n"
        "You will be given persona details and one multiple-choice question.\n"
        "Answer ONLY with a single letter: A, B, C, or D.\n"
        "Do not explain your choice.\n"
        "Stay consistent with the persona's background and current emotional state."
    )

    # Format persona information into readable block
    persona_block = format_persona(persona)

    post_results: List[SurveyResponse] = []
    transcript_updates: List[Message] = []

    # Ask Gemini one question at a time
    for item in survey_items:
        question = format_survey_item(item)

        user = (
            "Persona:\n"
            f"{persona_block}\n\n"
            "This is the POST-walk check-in (how you feel right now after completing the walk).\n\n"
            "Question (choose A/B/C/D):\n"
            f"{question}\n\n"
            "Answer:"
        )

        # Call Gemini to generate the pre-walk survey response
        raw = llm_chat_gemini(
            [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=0.2,
            max_output_tokens=120,
            min_delay_s=0.25,
        )

        letter = parse_choice_letter(raw)
        mapped = map_survey_choice(item, letter)

        post_results.append(
            {
                "prompt": mapped["prompt"],
                "choice_letter": mapped["choice_letter"],
                "choice_text": mapped["choice_text"],
            }
        )

        # Record the survey Q+A in transcript for traceability
        transcript_updates.append({"role": "system", "content": f"[Post-Survey] {item['prompt']}"})
        transcript_updates.append({"role": "persona", "content": f"{letter} ({mapped['choice_text']})"})

    # Return only the fields that were updated
    return {
        "post_survey": post_results,
        "transcript": state["transcript"] + transcript_updates,
    }


# Node #7: Organizes all the data from the walk into one clean record
# -------------------------------------------------------------------
def package_results(state: SimulationState) -> Dict[str, Any]:
    """
    Node: Packages the final simulation outputs into a single results object.

    Collects run metadata, persona info, surveys, and turn records into
    `results`, which downstream code exports to Google Sheets.
    """
    run_id = state["run_id"]
    walk_id = state["walk_id"]
    persona_id = state.get("persona_id", "")
    persona = state["persona"]
    pre_survey = state.get("pre_survey", [])
    post_survey = state.get("post_survey", [])
    turns = state.get("turns", [])
    num_turns = state.get("num_turns", len(turns))

    results = {
        "run_id": run_id,
        "walk_id": walk_id,
        "persona_id": persona_id,
        "num_turns": num_turns,
        "persona": persona,
        "pre_survey": pre_survey,
        "post_survey": post_survey,
        "turns": turns,
    }

    return {"results": results}
