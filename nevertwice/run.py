"""Run the same 40 tickets through three setups and write results/metrics.json and per-ticket traces.

  none     agents search the runbooks only and remember nothing
  private  each agent keeps its own memory (its own Meko datapack)
  shared   both agents share one Meko datapack: collective memory
"""
from __future__ import annotations

import argparse
import json
import time
from collections import Counter, defaultdict
from pathlib import Path

from .agent import SupportAgent
from .env import DATA, World
from .meko import Meko

ROOT = Path(__file__).resolve().parent.parent
AGENTS = ["tier1-atlas", "tier1-nova"]  # two shifts that never talk to each other


def wait_indexed(m: Meko, dp: str, conv: str, keys: list[str]):
    for _ in range(120):
        states = [m.tool("knowledgebase_document_status", datapack_id=dp, conversation_id=conv,
                         document_key=k).get("state") for k in keys]
        if all(s in ("completed", "ready", "done", "indexed") for s in states):
            return
        if any(s in ("failed", "error") for s in states):
            raise RuntimeError(f"indexing failed: {states}")
        time.sleep(1)
    raise TimeoutError("knowledge base did not finish indexing")


def new_datapack(m: Meko, name: str) -> str:
    dp = m.create_datapack(name)
    conv = m.conversation(dp, "nevertwice_setup", "kb-upload", {"purpose": "setup"})
    keys = [m.upload(dp, conv, "nevertwice_setup", str(p))["document_key"]
            for p in sorted((DATA / "kb").glob("*.md"))]
    wait_indexed(m, dp, conv, keys)
    return dp


def run_arm(arm: str, world: World, stamp: str) -> list[dict]:
    m = Meko()
    if arm == "private":
        dps = {a: new_datapack(m, f"nevertwice-{arm}-{a}-{stamp}") for a in AGENTS}
    else:
        dp = new_datapack(m, f"nevertwice-{arm}-{stamp}")
        dps = {a: dp for a in AGENTS}
    agents = {a: SupportAgent(a, m, dps[a], world, use_memory=(arm != "none"), arm=arm) for a in AGENTS}
    seen = Counter()
    out = []
    for i, t in enumerate(world.tickets):
        issue = world.truth[t["id"]]
        seen[issue] += 1
        tr = agents[AGENTS[i % 2]].handle(t)
        d = tr.__dict__.copy()
        d.update(issue=issue, occurrence=seen[issue])
        out.append(d)
        print(f"[{arm:7}] {t['id']} {tr.agent:11} {issue} #{seen[issue]} -> {tr.outcome:10} via {tr.resolved_by:7} "
              f"steps={len(tr.steps):2} tokens={tr.context_tokens:4} min={tr.minutes:3}")
        time.sleep(0.3)  # let Meko's sweep embed the newest memory before the next ticket
    if arm == "shared":
        promote_reused(m, dps[AGENTS[0]], out)
    metrics = m.tool("datapack_metrics", datapack_id=dps[AGENTS[0]],
                     conversation_id=m.conversation(dps[AGENTS[0]], "nevertwice_setup", "metrics", {}))
    return out, metrics, dps


def promote_reused(m: Meko, dp: str, traces: list[dict]):
    """Fixes reused by agents at least twice graduate from learnings into the datapack's collective memory."""
    uses = Counter(t["reused_memory"]["id"] for t in traces if t.get("reused_memory"))
    ids = [mid for mid, n in uses.items() if n >= 2]
    if ids:
        conv = m.conversation(dp, "nevertwice_curator", "promotion", {"purpose": "promotion"})
        res = m.tool("memory_promote", datapack_id=dp, conversation_id=conv, agent_id="nevertwice_curator",
                     memory_ids=ids)
        print(f"promoted {len(res.get('inserted_ids', []))} fixes reused 2+ times into collective memory")


def summarise(traces: list[dict]) -> dict:
    def agg(rows):
        n = len(rows) or 1
        return {"tickets": len(rows),
                "resolved": sum(r["outcome"] == "resolved" for r in rows),
                "avg_steps": round(sum(len(r["steps"]) for r in rows) / n, 2),
                "avg_tokens": round(sum(r["context_tokens"] for r in rows) / n, 1),
                "avg_minutes": round(sum(r["minutes"] for r in rows) / n, 1),
                "escalations": sum(any(s["kind"] == "escalate" for s in r["steps"]) for r in rows),
                "via_memory": sum(r["resolved_by"] == "memory" for r in rows),
                "avg_wall_ms": round(sum(r["wall_ms"] for r in rows) / n, 1)}
    first = [r for r in traces if r["occurrence"] == 1]
    repeat = [r for r in traces if r["occurrence"] > 1]
    cross = [r for r in repeat if r.get("reused_memory") and r["reused_memory"]["by"] != r["agent"]]
    return {"all": agg(traces), "first_time": agg(first), "repeat": agg(repeat),
            "repeat_reused_other_agents_fix": len(cross)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", default="none,private,shared")
    args = ap.parse_args()
    world = World()
    stamp = time.strftime("%Y%m%d%H%M%S")
    results, metas = {}, {}
    (ROOT / "results" / "traces").mkdir(parents=True, exist_ok=True)
    for arm in args.arms.split(","):
        traces, metrics, dps = run_arm(arm, world, stamp)
        results[arm] = summarise(traces)
        metas[arm] = {"meko_datapack_metrics": metrics, "datapacks": dps}
        (ROOT / "results" / "traces" / f"{arm}.json").write_text(json.dumps(traces, indent=1))
    out = {"generated": time.strftime("%Y-%m-%d %H:%M:%S"), "summary": results, "meko": metas}
    (ROOT / "results" / "metrics.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
