"""Sub-graph Irrigation Specialist (dokumen 17 §4.2, §6)."""
from typing import Any

from src.agent.irrigation.prompts import (
    IRRIGATION_ANALYZE_PROMPT,
    build_irrigation_gather_prompt,
    parse_irrigation_output,
)
from src.agent.router.keywords import SPECIALIST_TOOLS
from src.agent.shared.subgraph_factory import build_specialist_subgraph


def build_irrigation_subgraph(runtime: Any):
    """Membangun sub-graph Irrigation Agent dengan 6 tools irigasi."""
    return build_specialist_subgraph(
        runtime=runtime,
        tool_names=SPECIALIST_TOOLS["irrigation"],
        gather_prompt_fn=build_irrigation_gather_prompt,
        analyze_prompt=IRRIGATION_ANALYZE_PROMPT,
        parse_output_fn=parse_irrigation_output,
        specialist_name="irrigation",
    )
