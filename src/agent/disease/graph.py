"""Sub-graph Disease Specialist (dokumen 17 §4.3, §6)."""
from typing import Any

from src.agent.disease.prompts import (
    DISEASE_ANALYZE_PROMPT,
    build_disease_gather_prompt,
    parse_disease_output,
)
from src.agent.router.keywords import SPECIALIST_TOOLS
from src.agent.shared.subgraph_factory import build_specialist_subgraph


def build_disease_subgraph(runtime: Any):
    """Membangun sub-graph Disease Agent dengan 3 tools penyakit & knowledge base."""
    return build_specialist_subgraph(
        runtime=runtime,
        tool_names=SPECIALIST_TOOLS["disease"],
        gather_prompt_fn=build_disease_gather_prompt,
        analyze_prompt=DISEASE_ANALYZE_PROMPT,
        parse_output_fn=parse_disease_output,
        specialist_name="disease",
    )
