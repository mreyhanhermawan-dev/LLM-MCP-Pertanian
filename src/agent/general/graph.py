"""Sub-graph General Specialist & Fallback Agent (dokumen 17 §4.5, §6)."""
from typing import Any

from src.agent.general.prompts import (
    GENERAL_ANALYZE_PROMPT,
    build_general_gather_prompt,
    parse_general_output,
)
from src.agent.router.keywords import SPECIALIST_TOOLS
from src.agent.shared.subgraph_factory import build_specialist_subgraph


def build_general_subgraph(runtime: Any):
    """Membangun sub-graph General Agent dengan seluruh 9 tools MCP."""
    return build_specialist_subgraph(
        runtime=runtime,
        tool_names=SPECIALIST_TOOLS["general"],
        gather_prompt_fn=build_general_gather_prompt,
        analyze_prompt=GENERAL_ANALYZE_PROMPT,
        parse_output_fn=parse_general_output,
        specialist_name="general",
    )
