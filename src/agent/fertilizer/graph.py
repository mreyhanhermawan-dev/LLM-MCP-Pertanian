"""Sub-graph Fertilizer Specialist (dokumen 17 §4.4, §6)."""
from typing import Any

from src.agent.fertilizer.prompts import (
    FERTILIZER_ANALYZE_PROMPT,
    build_fertilizer_gather_prompt,
    parse_fertilizer_output,
)
from src.agent.router.keywords import SPECIALIST_TOOLS
from src.agent.shared.subgraph_factory import build_specialist_subgraph


def build_fertilizer_subgraph(runtime: Any):
    """Membangun sub-graph Fertilizer Agent dengan 3 tools pemupukan & knowledge base."""
    return build_specialist_subgraph(
        runtime=runtime,
        tool_names=SPECIALIST_TOOLS["fertilizer"],
        gather_prompt_fn=build_fertilizer_gather_prompt,
        analyze_prompt=FERTILIZER_ANALYZE_PROMPT,
        parse_output_fn=parse_fertilizer_output,
        specialist_name="fertilizer",
    )
