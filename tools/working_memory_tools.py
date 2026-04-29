"""Working-memory tools."""
from __future__ import annotations

from core.agent_loop import StepOutcome
from core.memory import MEM, get_global_memory


def update_checkpoint(handler, args):
    if "key_info" in args:
        handler.working["key_info"] = args["key_info"]
    if "related_sop" in args:
        handler.working["related_sop"] = args["related_sop"]
    handler.working["passed_sessions"] = 0
    yield "[Info] working memory updated.\n"
    return StepOutcome({"result": "updated"}, next_prompt=handler._anchor(skip=args.get("_index", 0) > 0))


_LONG_TERM_PROMPT = """### Distillation pass
You believe this task contained reusable knowledge. Update memory ONLY for facts that meet ALL three criteria:

  1. ACTION-VERIFIED — observed via successful tool calls.
  2. NON-VOLATILE — not a session ID, PID, timestamp, or one-off path.
  3. NON-OBVIOUS — not something easily recovered by another quick read or search.

Routing:
  - Stable facts → patch L2 (`memory/L2_facts/global_facts.md`).
  - Reusable workflows → write or patch one file in `memory/L3_sops/`.
  - Update L1 with a one-line pointer only when a new long-lived topic is added.

Hard rules:
  - Read `memory/L0_meta/memory_management_sop.md` before writing.
  - Prefer patching over overwrite.
  - If nothing qualifies, stop without writing.
"""


def start_long_term_update(handler, args):
    yield "[Info] entering long-term memory distillation.\n"
    sop_path = MEM / "L0_meta" / "memory_management_sop.md"
    if sop_path.exists():
        result = "Auto-loaded memory_management_sop.md:\n" + sop_path.read_text(encoding="utf-8")
    else:
        result = "Memory management SOP not found — do not write memory."
    return StepOutcome(result, next_prompt=_LONG_TERM_PROMPT + "\n" + get_global_memory())
