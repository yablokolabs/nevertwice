"""Build docs/index.html (the demo page) from results/metrics.json and the traces."""
from __future__ import annotations

import html
import json
from collections import defaultdict
from pathlib import Path

from .agent import RUNBOOKS, tokens

ROOT = Path(__file__).resolve().parent.parent
ARMS = [("none", "No memory", "#9aa0a6"), ("private", "Private memory per agent", "#f2a33a"),
        ("shared", "Shared Meko datapack", "#7c5cff")]


def bars(title, unit, values, fmt="{:.1f}"):
    w, h, pad = 420, 200, 30
    mx = max(v for _, v, _ in values) * 1.15 or 1
    bw = (w - 2 * pad) / len(values) * 0.6
    out = [f'<svg viewBox="0 0 {w} {h + 50}" class="chart"><text x="{w/2}" y="16" class="ct">{title}</text>']
    for i, (label, v, color) in enumerate(values):
        x = pad + i * (w - 2 * pad) / len(values) + bw * 0.33
        bh = (h - 40) * v / mx
        y = h - bh
        out.append(f'<rect x="{x:.0f}" y="{y:.0f}" width="{bw:.0f}" height="{bh:.0f}" rx="4" fill="{color}"/>')
        out.append(f'<text x="{x + bw/2:.0f}" y="{y - 6:.0f}" class="cv">{fmt.format(v)}{unit}</text>')
        out.append(f'<text x="{x + bw/2:.0f}" y="{h + 18}" class="cl">{label}</text>')
    out.append("</svg>")
    return "".join(out)


def curve(traces_by_arm):
    w, h, pad = 860, 260, 46
    series = {}
    for arm, _, color in ARMS:
        by = defaultdict(list)
        for t in traces_by_arm[arm]:
            by[min(t["occurrence"], 5)].append(t["minutes"])
        series[arm] = [(k, sum(v) / len(v)) for k, v in sorted(by.items())]
    mx = max(v for s in series.values() for _, v in s) * 1.1
    X = lambda k: pad + (k - 1) * (w - 2 * pad) / 4
    Y = lambda v: h - pad - (h - 2 * pad) * v / mx
    out = [f'<svg viewBox="0 0 {w} {h}" class="chart wide"><text x="{w/2}" y="18" class="ct">'
           'Minutes to resolve, by how many times the issue had been seen before</text>']
    for k in range(1, 6):
        out.append(f'<text x="{X(k):.0f}" y="{h - 18}" class="cl">{"1st" if k == 1 else ("5th+" if k == 5 else f"{k}th" if k > 3 else ["", "", "2nd", "3rd"][k])}</text>')
    for v in range(0, int(mx) + 1, 10):
        out.append(f'<line x1="{pad}" x2="{w - pad}" y1="{Y(v):.0f}" y2="{Y(v):.0f}" class="grid"/>'
                   f'<text x="{pad - 8}" y="{Y(v) + 4:.0f}" class="cy">{v}</text>')
    for arm, label, color in ARMS:
        pts = " ".join(f"{X(k):.0f},{Y(v):.0f}" for k, v in series[arm])
        out.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="3"/>')
        for k, v in series[arm]:
            out.append(f'<circle cx="{X(k):.0f}" cy="{Y(v):.0f}" r="4" fill="{color}"/>')
    out.append("</svg>")
    return "".join(out)


def walkthrough(t, note):
    rows = []
    for s in t["steps"]:
        extra = ""
        if s["kind"] == "context_search" and s.get("memories"):
            top = s["memories"][:3]
            extra = "<br><small>" + "; ".join(f"{m['id'][:8]} by {m['by']} sim {m['score']}" for m in top) + "</small>"
        rows.append(f"<tr><td>{s['n']}</td><td><code>{s['kind']}</code></td><td>{html.escape(s['detail'][:160])}{extra}</td></tr>")
    return (f"<div class='trace'><h4>{t['ticket']} · {t['agent']} · issue seen {t['occurrence']}× · "
            f"{t['minutes']} min · resolved via {t['resolved_by']}</h4><p>{note}</p>"
            f"<table>{''.join(rows)}</table></div>")


def main():
    m = json.loads((ROOT / "results" / "metrics.json").read_text())
    S = m["summary"]
    tr = {a: json.loads((ROOT / "results" / "traces" / f"{a}.json").read_text()) for a, _, _ in ARMS}
    rep = {a: S[a]["repeat"] for a, _, _ in ARMS}
    kb_tokens = sum(tokens(f"{c['check']} {c['desc']} {c['fix']}") for rb in RUNBOOKS.values() for c in rb["checks"])

    shared = {t["ticket"]: t for t in tr["shared"]}
    human_first = next(t for t in tr["shared"] if t["resolved_by"] == "human")
    human_reuse = next((t for t in tr["shared"] if t.get("reused_memory") and t["reused_memory"].get("approved_by", "").startswith("senior")), None)
    cross = next(t for t in tr["shared"] if t.get("reused_memory") and t["reused_memory"]["by"] != t["agent"])
    first_rb = next(t for t in tr["shared"] if t["resolved_by"] == "runbook" and t["agent"] == cross["reused_memory"]["by"]
                    and t["issue"] == cross["issue"])

    cut_min = 100 * (1 - rep["shared"]["avg_minutes"] / rep["none"]["avg_minutes"])
    cut_steps = 100 * (1 - rep["shared"]["avg_steps"] / rep["none"]["avg_steps"])
    cut_tok = 100 * (1 - rep["shared"]["avg_tokens"] / rep["none"]["avg_tokens"])
    meko_eff = m["meko"]["shared"]["meko_datapack_metrics"]["context_efficiency"]

    table = "".join(
        f"<tr><td><span class='dot' style='background:{c}'></span>{l}</td>"
        f"<td>{S[a]['all']['resolved']}/{S[a]['all']['tickets']}</td>"
        f"<td>{rep[a]['avg_steps']}</td><td>{rep[a]['avg_minutes']}</td><td>{rep[a]['avg_tokens']}</td>"
        f"<td>{S[a]['all']['escalations']}</td><td>{rep[a]['via_memory']}/{rep[a]['tickets']}</td>"
        f"<td>{S[a]['repeat_reused_other_agents_fix']}</td></tr>" for a, l, c in ARMS)

    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>NeverTwice · support agents that never solve it twice · built on Meko</title>
<style>
body{{font:16px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;margin:0;background:#0d0d12;color:#e8e8ef}}
main{{max-width:960px;margin:auto;padding:32px 20px 80px}} h1{{font-size:40px;margin:0 0 6px}} h2{{margin-top:48px}}
.sub{{color:#a9a9b8;font-size:18px}} .kpis{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:28px 0}}
.kpi{{background:#17171f;border:1px solid #2a2a36;border-radius:12px;padding:16px}} .kpi b{{font-size:30px;color:#b9a7ff;display:block}}
.kpi span{{color:#a9a9b8;font-size:14px}} .charts{{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}}
.chart{{background:#17171f;border:1px solid #2a2a36;border-radius:12px;width:100%}} .wide{{margin-top:12px}}
.ct{{fill:#e8e8ef;font-size:13px;text-anchor:middle;font-weight:600}} .cv{{fill:#e8e8ef;font-size:12px;text-anchor:middle}}
.cl{{fill:#a9a9b8;font-size:11px;text-anchor:middle}} .cy{{fill:#a9a9b8;font-size:11px;text-anchor:end}} .grid{{stroke:#2a2a36}}
table{{border-collapse:collapse;width:100%;font-size:14px}} td,th{{border-bottom:1px solid #2a2a36;padding:6px 8px;text-align:left;vertical-align:top}}
th{{color:#a9a9b8;font-weight:500}} .dot{{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:8px}}
.trace{{background:#17171f;border:1px solid #2a2a36;border-radius:12px;padding:12px 16px;margin:12px 0}} .trace h4{{margin:4px 0}}
code{{color:#c9f26b}} small{{color:#a9a9b8}} a{{color:#b9a7ff}} .legend span{{margin-right:18px}}
@media(max-width:760px){{.kpis,.charts{{grid-template-columns:1fr 1fr}}}}
</style></head><body><main>
<h1>NeverTwice</h1>
<div class="sub">If one support agent fixed it yesterday, every agent knows it today. Two tier-1 agents on different shifts share one
<b>Meko</b> datapack: they search before solving, save only verified fixes, learn from human escalations, and every reuse is traced.<br>
<small>ContextCon Theme 8, Do More With Fewer Tokens: same multi-agent task, baseline vs Meko, quality held at 40/40 resolved.</small></div>
<div class="kpis">
<div class="kpi"><b>{cut_min:.0f}%</b><span>less handle time on repeat tickets (vs no memory)</span></div>
<div class="kpi"><b>{cut_steps:.0f}%</b><span>fewer steps on repeat tickets</span></div>
<div class="kpi"><b>{S['shared']['repeat_reused_other_agents_fix']}</b><span>repeat tickets solved with the <i>other</i> shift's fix</span></div>
<div class="kpi"><b>{S['none']['all']['escalations']} → {S['shared']['all']['escalations']}</b><span>human escalations, 40 tickets</span></div>
</div>
<h2>Same 40 tickets, three setups</h2>
<p class="legend">{''.join(f"<span><span class='dot' style='background:{c}'></span>{l}</span>" for _, l, c in ARMS)}</p>
<div class="charts">
{bars("Steps per repeat ticket", "", [(l.split()[0], rep[a]["avg_steps"], c) for a, l, c in ARMS])}
{bars("Minutes per repeat ticket", "", [(l.split()[0], rep[a]["avg_minutes"], c) for a, l, c in ARMS])}
{bars("Context tokens per repeat ticket", "", [(l.split()[0], rep[a]["avg_tokens"], c) for a, l, c in ARMS], "{:.0f}")}
</div>
{curve(tr)}
<table><tr><th>Setup</th><th>Resolved</th><th>Steps (repeat)</th><th>Minutes (repeat)</th><th>Tokens (repeat)</th><th>Escalations</th><th>Repeat via memory</th><th>Used other agent's fix</th></tr>{table}</table>
<p><small>40 synthetic tickets for "Ledgerly", an invoicing SaaS: 9 root causes, each repeated 3 to 6 times in different words, 2 of them not in any runbook.
Tickets alternate between agents <code>tier1-atlas</code> and <code>tier1-nova</code>. Minutes use a fixed cost per action (check 4, runbook read 2, fix 3, verify 2, escalation 45).
Tokens are the text each agent puts in its context (about 4 characters a token). Stuffing all 30 runbook sections into every prompt would be about {kb_tokens} tokens a ticket;
token use is {cut_tok:.0f}% lower on repeat tickets with shared memory than with runbook search alone. Meko's own <code>datapack_metrics</code> for the shared datapack:
{meko_eff['saved_pct']}% of context tokens saved by <code>context_search</code> against sending the whole datapack.</small></p>

<h2>How it works</h2>
<ol>
<li><b>Search before solving.</b> Each ticket starts with one <code>context_search</code> over memory, the knowledge base (6 runbooks uploaded with <code>knowledgebase_upload_file</code>) and past conversations.</li>
<li><b>Recall first.</b> Verified fixes similar to the ticket (or in the same runbook category) are tried first. A wrong recall costs one check, then the agent falls back.</li>
<li><b>Runbook second.</b> The agent works the runbooks the knowledge base points to, in order, one check at a time.</li>
<li><b>Human third.</b> If the runbooks run out, it escalates. The senior engineer's fix is verified, then saved with <code>approved_by</code>.</li>
<li><b>Learn only what worked.</b> A fix is written with <code>memory_add</code> only after verification passes (the human-in-the-loop gate). Metadata keeps the check, fix, cause, category, approver and source ticket.</li>
<li><b>Graduate the best.</b> Fixes reused 2+ times are promoted with <code>memory_promote</code> into the datapack's collective memory and knowledge base.</li>
<li><b>Show the work.</b> Every ticket is a Meko conversation (<code>conversation_create</code>, <code>conversation_add_message</code> with the plan), every call lands in Meko's call log, and our trace records which memory, by which agent, at what similarity, decided the fix.</li>
</ol>

<h2>Trace walkthroughs</h2>
{walkthrough(first_rb, "First time this issue is seen: the agent works the runbook and saves the verified fix.")}
{walkthrough(cross, f"The other shift meets the same issue in different words and reuses {first_rb['agent']}'s fix straight away.")}
{walkthrough(human_first, "Not in any runbook: the agent escalates, and the human's approved fix becomes memory.")}
{walkthrough(human_reuse, "Next time, no escalation: the human-approved fix is recalled and verified.") if human_reuse else ""}

<h2>Demo video</h2>
<video controls preload="metadata" style="width:100%;border-radius:12px;border:1px solid #2a2a36" src="media/NeverTwice_demo.mp4"></video>
<p><a href="media/NeverTwice_slides.pdf">Slides (PDF)</a></p>
<h2>Run it</h2>
<p>Local Meko (open source, Apache-2.0), no API keys: install Meko, <code>meko start</code>, then <code>python3 -m nevertwice.run && python3 -m nevertwice.report</code>.
Source: <a href="https://github.com/yablokolabs/nevertwice">github.com/yablokolabs/nevertwice</a>.</p>
<p><small>Generated {m['generated']} UTC from results/metrics.json.</small></p>
</main></body></html>"""
    (ROOT / "docs" / "index.html").write_text(page)
    print("wrote docs/index.html")


if __name__ == "__main__":
    main()
