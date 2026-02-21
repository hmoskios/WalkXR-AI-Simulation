
from __future__ import annotations
from langgraph.graph import StateGraph, END
from state import SimulationState
from nodes import (
    persona_pre_survey,
    generate_prompt,
    evaluate_prompt,
    persona_respond,
    record_turn,
    persona_post_survey,
    package_results,)

def build_graph():
    """
    Builds and compiles the LangGraph state machine for a WalkXR simulation run.

    Workflow:
        pre_survey -> generate_prompt -> evaluate_prompt -> persona_respond -> record_turn
        -> (repeat until turn_index reaches num_turns) -> post_survey -> package_results -> END

    Returns:
        A compiled LangGraph runnable that accepts an initial SimulationState and returns a final state.
    """
    builder = StateGraph(SimulationState)

    # Nodes
    builder.add_node("pre_survey", persona_pre_survey)
    builder.add_node("generate_prompt", generate_prompt)
    builder.add_node("evaluate_prompt", evaluate_prompt)
    builder.add_node("persona_respond", persona_respond)
    builder.add_node("record_turn", record_turn)
    builder.add_node("post_survey", persona_post_survey)
    builder.add_node("package_results", package_results)

    # Starting point/node
    builder.set_entry_point("pre_survey")

    # Fixed edges
    builder.add_edge("pre_survey", "generate_prompt")
    builder.add_edge("generate_prompt", "evaluate_prompt")
    builder.add_edge("evaluate_prompt", "persona_respond")
    builder.add_edge("persona_respond", "record_turn")

    # Conditional edge (the simulation continues to iterate until num_turns has been reached)
    def should_continue(state: SimulationState) -> str:
        return "continue" if state["turn_index"] < state["num_turns"] else "stop"

    builder.add_conditional_edges(
        "record_turn",
        should_continue,
        {"continue": "generate_prompt",  # if should_continue returns continue, then generate_prompt
         "stop": "post_survey",},)  # if should _continue returns stop, then post_survey

    # Fixed edges
    builder.add_edge("post_survey", "package_results")
    builder.add_edge("package_results", END)  # END indicates that the graph is done

    # Compile blueprint into exeutable graph
    return builder.compile()

graph = build_graph()
