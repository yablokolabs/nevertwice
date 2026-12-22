"""Tier-1 support agents that search Meko before solving and save only verified fixes back to it."""
from __future__ import annotations

import json
import math
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

from .env import COST_MIN, DATA, World
from .meko import Meko

RUNBOOKS = json.loads((DATA / "runbooks.json").read_text())

# A memory is tried first when it is this similar to the ticket, or a bit less similar but filed
# under the same runbook category that the knowledge base points to.
RECALL_STRONG = 0.55
RECALL_SAME_CATEGORY = 0.30


def tokens(text: str) -> int:
    """Rough token count (about 4 characters a token), the same estimate for every arm."""
    return math.ceil(len(text) / 4)


@dataclass
class Trace:
    ticket: str
    agent: str
    arm: str
    steps: list = field(default_factory=list)
    context_tokens: int = 0
    minutes: int = 0
    outcome: str = ""
    resolved_by: str = ""
    reused_memory: dict | None = None
    saved_memory: str | None = None
    meko_token_savings: dict | None = None
    wall_ms: float = 0.0

    def step(self, kind: str, detail: str, tok: int = 0, **extra):
        self.steps.append({"n": len(self.steps) + 1, "kind": kind, "detail": detail, "tokens": tok, **extra})
        self.context_tokens += tok
        self.minutes += COST_MIN.get(kind, 0)


class SupportAgent:
    def __init__(self, name: str, meko: Meko, datapack: str, world: World, *, use_memory: bool, arm: str):
        self.name = name
        self.meko = meko
        self.datapack = datapack
        self.world = world
        self.use_memory = use_memory
        self.arm = arm

    # ------------------------------------------------------------------
    def handle(self, ticket: dict) -> Trace:
        t0 = time.perf_counter()
        tr = Trace(ticket=ticket["id"], agent=self.name, arm=self.arm)
        tr.step("read_ticket", ticket["text"], tokens(ticket["text"]))
        conv = self.meko.conversation(self.datapack, self.name, ticket["id"],
                                      {"ticket": ticket["id"], "end_user_id": ticket["customer"]})

        # 1. Search before solving: one context_search over memory, knowledge base and past conversations.
        res = self.meko.tool("context_search", datapack_id=self.datapack, conversation_id=conv,
                             agent_id=self.name, query=ticket["text"], limit=5,
                             force_source=None if self.use_memory else "knowledge_base")
        tr.meko_token_savings = res.get("token_savings")
        kb = res["results"].get("knowledge_base") or []
        mems = [m for m in (res["results"].get("memory") or [])
                if (m.get("metadata") or {}).get("kind") == "verified_fix"]
        mems.sort(key=lambda m: m.get("raw_similarity_score") or m["score"], reverse=True)
        categories = self._categories(kb, mems)
        category = categories[0] if categories else ""
        tr.step("context_search", f"{len(mems)} verified fixes, {len(kb)} runbook chunks; runbook points to '{category}'",
                0, memories=[{"id": m["id"], "score": round(m.get("raw_similarity_score") or m["score"], 3),
                              "check": m["metadata"].get("check"), "by": m.get("agent_id")} for m in mems])

        tried: set[str] = set()
        # 2. Collective memory first: try the checks of similar fixes other agents verified.
        for m in mems:
            meta = m["metadata"]
            score = m.get("raw_similarity_score") or m["score"]
            if not (score >= RECALL_STRONG or (score >= RECALL_SAME_CATEGORY and meta.get("category") == category)):
                continue
            check = meta["check"]
            if check in tried:
                continue
            tried.add(check)
            tr.step("memory_recall", f"recall fix {m['id'][:8]} by {m.get('agent_id')} (similarity {score:.2f})",
                    tokens(m["memory"]), memory_id=m["id"])
            if self._run_check(tr, ticket, check):
                tr.reused_memory = {"id": m["id"], "by": m.get("agent_id"), "score": round(score, 3),
                                    "approved_by": meta.get("approved_by")}
                return self._close(tr, ticket, conv, check, meta["fix"], meta.get("cause", ""), "memory",
                                   meta.get("approved_by"), t0, save=False)

        # 3. No memory helped: work the runbooks the knowledge base points to, most likely first.
        for cat in categories[:2]:
            rb = RUNBOOKS[cat]
            for c in rb["checks"]:
                if c["check"] in tried:
                    continue
                tried.add(c["check"])
                section = f"Check: {c['check']}. {c['desc']} Fix if confirmed: {c['fix']}"
                tr.step("kb_read", f"runbook '{cat}' > {c['check']}", tokens(section))
                if self._run_check(tr, ticket, c["check"]):
                    return self._close(tr, ticket, conv, c["check"], c["fix"], c["desc"], "runbook",
                                       "agent-verified", t0, save=self.use_memory, category=cat)

        # 4. Nothing worked: escalate to the human desk; its approved fix becomes memory.
        tr.step("escalate", "runbook exhausted; escalated to senior support")
        h = self.world.human_desk(ticket["id"])
        if h and self._run_check(tr, ticket, h["check"]):
            return self._close(tr, ticket, conv, h["check"], h["fix"], h["cause"], "human",
                               h["approved_by"], t0, save=self.use_memory, category=category)
        tr.outcome = "unresolved"
        tr.wall_ms = (time.perf_counter() - t0) * 1000
        return tr

    # ------------------------------------------------------------------
    def _categories(self, kb: list, mems: list) -> list[str]:
        """Runbook categories ranked by the knowledge-base hits (in Meko's order) and strong memories."""
        score: dict[str, float] = {}
        for rank, chunk in enumerate(kb):
            m = re.search(r"\[runbook: (\w+)\]", chunk.get("chunk_text", "")) or \
                re.search(r"Document: (\w+)", chunk.get("chunk_text", ""))
            if m and m.group(1) in RUNBOOKS:
                score[m.group(1)] = score.get(m.group(1), 0) + 1.0 / (rank + 1)
        for mem in mems:
            cat = (mem.get("metadata") or {}).get("category")
            sim = mem.get("raw_similarity_score") or mem["score"]
            if cat in RUNBOOKS and sim >= 0.45:
                score[cat] = score.get(cat, 0) + sim
        return sorted(score, key=score.get, reverse=True)

    def _run_check(self, tr: Trace, ticket: dict, check: str) -> bool:
        ok = self.world.run_check(ticket["id"], check)
        tr.step("check", f"{check} -> {'confirmed' if ok else 'not it'}", 20, check=check, confirmed=ok)
        return ok

    def _close(self, tr, ticket, conv, check, fix, cause, via, approved_by, t0, *, save, category=""):
        tr.step("fix", fix, tokens(fix))
        verified = self.world.verify(ticket["id"], check)
        tr.step("verify", "customer confirms resolved" if verified else "still broken", 10, verified=verified)
        tr.outcome = "resolved" if verified else "failed_verification"
        tr.resolved_by = via
        reply = f"Thanks for the report. We found the cause and fixed it: {fix}"
        # Human-in-the-loop gate: only fixes that passed verification are written to memory.
        if save and verified:
            text = (f"Verified fix. Symptom: {ticket['text']} Root cause: {cause} "
                    f"Diagnostic check: {check}. Fix: {fix}")
            out = self.meko.tool("memory_add", datapack_id=self.datapack, conversation_id=conv,
                                 agent_id=self.name, text=text,
                                 metadata={"kind": "verified_fix", "check": check, "fix": fix,
                                           "cause": cause, "category": category,
                                           "approved_by": approved_by, "ticket": ticket["id"]})
            tr.saved_memory = out["results"][0]["id"]
            tr.step("memory_add", f"saved verified fix {tr.saved_memory[:8]} (approved by {approved_by})")
        plan = [s["detail"] for s in tr.steps if s["kind"] in ("context_search", "memory_recall", "check", "escalate")][:4]
        self.meko.tool("conversation_add_message", datapack_id=self.datapack, conversation_id=conv,
                       agent_id=self.name, input=ticket["text"], output=reply, plan=plan,
                       metadata={"ticket": ticket["id"], "resolved_by": via, "check": check,
                                 "steps": len(tr.steps)})
        tr.wall_ms = (time.perf_counter() - t0) * 1000
        return tr
