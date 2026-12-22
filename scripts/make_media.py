"""Render the slide deck (media/NeverTwice_slides.pdf) and the demo video (media/NeverTwice_demo.mp4)
from results/. Needs Pillow and ffmpeg."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "media"
FR = OUT / "frames"
W, H = 1920, 1080
BG, FG, MUTED, CARD, LINE = (13, 13, 18), (236, 236, 243), (160, 160, 178), (23, 23, 31), (42, 42, 54)
PURPLE, ORANGE, GREY, LIME = (124, 92, 255), (242, 163, 58), (154, 160, 166), (201, 242, 107)
F = "/usr/share/fonts/opentype/inter/Inter-{}.otf"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"


def font(size, weight="Regular"):
    try:
        return ImageFont.truetype(F.format(weight), size)
    except OSError:
        return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", size)


def base(title=None, kicker=None):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    if kicker:
        d.text((120, 90), kicker.upper(), font=font(28, "SemiBold"), fill=PURPLE)
    if title:
        d.text((120, 135), title, font=font(64, "Bold"), fill=FG)
    d.text((120, H - 70), "NeverTwice  ·  built on Meko by YugabyteDB  ·  ContextCon 2027", font=font(24), fill=MUTED)
    return im, d


def wrap(d, text, fnt, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=fnt) > width and cur:
            lines.append(cur)
            cur = w
        else:
            cur = t
    lines.append(cur)
    return lines


def para(d, xy, text, size=36, fill=FG, width=1680, gap=12, weight="Regular"):
    x, y = xy
    fnt = font(size, weight)
    for line in wrap(d, text, fnt, width):
        d.text((x, y), line, font=fnt, fill=fill)
        y += size + gap
    return y


def bullets(d, xy, items, size=38, width=1600):
    x, y = xy
    for it in items:
        d.ellipse((x, y + size * 0.35, x + 14, y + size * 0.35 + 14), fill=PURPLE)
        y = para(d, (x + 40, y), it, size=size, width=width) + 22
    return y


def card(d, box, fill=CARD):
    d.rounded_rectangle(box, radius=24, fill=fill, outline=LINE, width=2)


def bar_chart(d, box, title, vals, fmt="{:.1f}"):
    x0, y0, x1, y1 = box
    card(d, box)
    d.text(((x0 + x1) / 2, y0 + 40), title, font=font(30, "SemiBold"), fill=FG, anchor="mm")
    mx = max(v for _, v, _ in vals) * 1.2
    n = len(vals)
    slot = (x1 - x0 - 80) / n
    base_y = y1 - 80
    top = y0 + 110
    for i, (label, v, col) in enumerate(vals):
        bx = x0 + 40 + i * slot + slot * 0.2
        bw = slot * 0.6
        bh = (base_y - top) * v / mx
        d.rounded_rectangle((bx, base_y - bh, bx + bw, base_y), radius=10, fill=col)
        d.text((bx + bw / 2, base_y - bh - 30), fmt.format(v), font=font(32, "Bold"), fill=FG, anchor="mm")
        d.text((bx + bw / 2, base_y + 36), label, font=font(26), fill=MUTED, anchor="mm")


def main():
    FR.mkdir(parents=True, exist_ok=True)
    m = json.loads((ROOT / "results" / "metrics.json").read_text())
    S = m["summary"]
    rep = {a: S[a]["repeat"] for a in S}
    tr = {a: json.loads((ROOT / "results" / "traces" / f"{a}.json").read_text()) for a in S}
    arms = [("none", "No memory", GREY), ("private", "Private", ORANGE), ("shared", "Shared Meko", PURPLE)]
    cut_min = round(100 * (1 - rep["shared"]["avg_minutes"] / rep["none"]["avg_minutes"]))
    slides = []  # (image, seconds)

    # 1 title
    im, d = base()
    d.text((120, 300), "NeverTwice", font=font(150, "Bold"), fill=FG)
    para(d, (124, 490), "Support agents that never solve the same problem twice.", 52, MUTED)
    para(d, (124, 600), "Two shifts. One shared Meko datapack. Every fix verified, remembered, reused and traced.", 40)
    d.text((124, 800), "ContextCon: Remember Everything  ·  Theme 8: Do More With Fewer Tokens", font=font(32, "SemiBold"), fill=PURPLE)
    d.text((124, 850), "Santhosh Balasa  ·  Yabloko Labs", font=font(32), fill=MUTED)
    slides.append((im, 8))

    # 2 problem
    im, d = base("Support keeps solving the same problem", "The problem")
    bullets(d, (130, 290), [
        "An AI support agent fixes an issue. The fix lives in that one conversation.",
        "The next agent, or the same agent tomorrow, works it out from scratch.",
        "The night shift relearns what the day shift fixed an hour ago.",
        "Human escalations fix the hard ones, then the fix is lost in a chat thread.",
        "Cost: time, tokens, escalations and customer patience. Answers drift apart.",
    ])
    slides.append((im, 12))

    # 3 idea / flow
    im, d = base("Search before solving. Save only what worked.", "The idea")
    steps = [("1  context_search", "memory + knowledge base + past conversations in one call"),
             ("2  Recall", "try verified fixes other agents saved, best match first"),
             ("3  Runbook", "work the runbook the knowledge base points to, check by check"),
             ("4  Human", "runbooks exhausted? escalate; the approved fix is verified"),
             ("5  memory_add", "only after verification: check, fix, cause, approver, ticket"),
             ("6  memory_promote", "fixes reused twice graduate into collective memory")]
    y = 280
    for i, (a, b) in enumerate(steps):
        card(d, (120, y, 1800, y + 100))
        d.text((160, y + 50), a, font=font(38, "Bold"), fill=LIME if i in (0, 4, 5) else FG, anchor="lm")
        d.text((640, y + 50), b, font=font(32), fill=MUTED, anchor="lm")
        y += 118
    slides.append((im, 16))

    # 4 meko features
    im, d = base("Meko at the core", "Built on Meko")
    rows = [("Datapack", "one governed workspace shared by both shifts"),
            ("Knowledge base", "6 runbooks via knowledgebase_upload_file, hybrid search"),
            ("context_search", "the first call on every ticket"),
            ("memory_add + metadata", "verified fixes with check, fix, cause, category, approved_by"),
            ("Learnings → memory_promote", "9 reused fixes promoted to collective memory"),
            ("Conversations + call log", "every ticket is a conversation; every call is logged"),
            ("datapack_metrics", f"{m['meko']['shared']['meko_datapack_metrics']['context_efficiency']['saved_pct']}% context tokens saved vs sending the whole datapack")]
    y = 280
    for a, b in rows:
        d.text((140, y), a, font=font(36, "SemiBold"), fill=LIME)
        d.text((760, y), b, font=font(34), fill=FG)
        y += 86
    slides.append((im, 14))

    # 5 experiment
    im, d = base("The experiment", "Same tickets, three setups")
    bullets(d, (130, 290), [
        "40 tickets for Ledgerly, an invoicing SaaS: 9 root causes, each repeated 3 to 6 times in different words.",
        "2 causes are in no runbook (UPI AutoPay mandate caps, duplicate QuickBooks links): only a human knows them.",
        "Agents tier1-atlas and tier1-nova take turns. They never talk to each other directly.",
        "Agents can't see the answer key: they run diagnostic checks and learn if a check confirms the cause.",
        "Setups: no memory  ·  private memory per agent  ·  one shared Meko datapack.",
    ], size=36)
    slides.append((im, 14))

    # 6a theme 8 framing
    im, d = base("Do more with fewer tokens", "Theme 8")
    bullets(d, (130, 290), [
        "A real multi-agent task: two support shifts working 40 tickets with diagnostic checks.",
        f"Baseline: runbook search only. {rep['none']['avg_tokens']:.0f} context tokens and {rep['none']['avg_steps']} steps per repeat ticket.",
        f"With a shared Meko datapack: {rep['shared']['avg_tokens']:.0f} tokens and {rep['shared']['avg_steps']} steps per repeat ticket, {round(100*(1-rep['shared']['avg_tokens']/rep['none']['avg_tokens']))}% fewer tokens.",
        "Quality held equal: 40/40 tickets resolved in every setup, every fix verified before it counts.",
        f"Meko's own datapack_metrics: context_search sent {m['meko']['shared']['meko_datapack_metrics']['context_efficiency']['saved_pct']}% fewer tokens than sending the whole datapack.",
    ], size=36)
    slides.append((im, 14))

    # 6 results bars
    im, d = base("Repeat tickets get solved faster", "Results")
    bar_chart(d, (110, 270, 680, 900), "Minutes per repeat ticket", [(l, rep[a]["avg_minutes"], c) for a, l, c in arms])
    bar_chart(d, (700, 270, 1270, 900), "Steps per repeat ticket", [(l, rep[a]["avg_steps"], c) for a, l, c in arms])
    bar_chart(d, (1290, 270, 1810, 900), "Human escalations (40 tickets)", [(l, S[a]["all"]["escalations"], c) for a, l, c in arms], "{:.0f}")
    d.text((120, 940), f"{cut_min}% less handle time on repeat tickets.  {S['shared']['repeat_reused_other_agents_fix']} repeats solved with the other shift's fix.  40/40 resolved in every setup.",
           font=font(32, "SemiBold"), fill=FG)
    slides.append((im, 16))

    # 7 learning curve
    im, d = base("The desk learns", "Learning curve")
    card(d, (110, 270, 1810, 940))
    from collections import defaultdict
    X = lambda k: 260 + (k - 1) * 360
    mx = 45
    Y = lambda v: 860 - 480 * v / mx
    for v in range(0, 46, 15):
        d.line((200, Y(v), 1760, Y(v)), fill=LINE, width=2)
        d.text((180, Y(v)), str(v), font=font(24), fill=MUTED, anchor="rm")
    for k, lab in zip(range(1, 6), ["1st time", "2nd", "3rd", "4th", "5th+"]):
        d.text((X(k), 900), lab, font=font(28), fill=MUTED, anchor="mm")
    for a, l, c in arms:
        by = defaultdict(list)
        for t in tr[a]:
            by[min(t["occurrence"], 5)].append(t["minutes"])
        pts = [(X(k), Y(sum(v) / len(v))) for k, v in sorted(by.items())]
        d.line(pts, fill=c, width=8)
        for p in pts:
            d.ellipse((p[0] - 10, p[1] - 10, p[0] + 10, p[1] + 10), fill=c)
    for j, (a, l, c) in enumerate(arms):
        lx = 1100 + j * 230
        d.rounded_rectangle((lx, 312, lx + 26, 338), radius=6, fill=c)
        d.text((lx + 38, 325), l, font=font(28, "SemiBold"), fill=c, anchor="lm")
    d.text((240, 300), "Average minutes to resolve, by how often the issue had been seen", font=font(30), fill=FG)
    slides.append((im, 12))

    # 8 trace: cross-agent
    def trace_slide(title, kicker, tickets, note):
        im, d = base(title, kicker)
        y = 270
        for tid, label in tickets:
            t = next(x for x in tr["shared"] if x["ticket"] == tid)
            steps = t["steps"] if len(t["steps"]) <= 6 else t["steps"][:2] + [{"n": "…", "kind": "…", "detail": f"{len(t['steps']) - 5} more steps"}] + t["steps"][-3:]
            card(d, (110, y, 1810, y + 74 + 36 * len(steps)))
            d.text((140, y + 18), f"{tid} · {t['agent']} · {label} · {t['minutes']} min", font=font(30, "Bold"), fill=LIME)
            yy = y + 64
            for s in steps:
                d.text((160, yy), f"{s['n']}", font=ImageFont.truetype(MONO, 22), fill=MUTED)
                d.text((220, yy), s["kind"], font=ImageFont.truetype(MONO, 22), fill=PURPLE)
                det = s["detail"] if len(s["detail"]) <= 88 else s["detail"][:85] + "…"
                d.text((470, yy), det, font=font(24), fill=FG)
                yy += 36
            y = yy + 34
        para(d, (120, y), note, 28, MUTED)
        return im
    slides.append((trace_slide("One shift's fix, the other shift's win", "Trace walkthrough",
                               [("T06", "first time: works the runbook, saves the fix"), ("T09", "same issue, new words: recalls nova's fix")],
                               "T09 is a different customer and different wording. Meko's context_search returns nova's verified DKIM fix at similarity 0.49, filed under the same runbook."), 16))
    slides.append((trace_slide("Ask a human once. Never again.", "Human in the loop",
                               [("T02", "in no runbook: escalated, human fix saved"), ("T29", "recalls the human-approved fix")],
                               "Only verified fixes are saved, tagged approved_by: senior-support (human). 83 minutes the first time, 10 the next."), 16))

    # 10 closing
    im, d = base("Why it matters", "Impact")
    bullets(d, (130, 290), [
        f"Repeat tickets: {rep['none']['avg_minutes']} → {rep['shared']['avg_minutes']} minutes, {rep['none']['avg_steps']} → {rep['shared']['avg_steps']} steps, {rep['none']['avg_tokens']:.0f} → {rep['shared']['avg_tokens']:.0f} context tokens.",
        f"Escalations: {S['none']['all']['escalations']} → {S['shared']['all']['escalations']}. Each unknown issue reaches a human once.",
        "Private memory helps, but each shift relearns. Collective memory is the difference.",
        "Every decision is traceable: which memory, written by whom, at what similarity, approved by whom.",
        "Runs on local, open-source Meko with no API keys:  meko start  →  python3 -m nevertwice.run",
    ], size=36)
    d.text((130, 900), "github.com/yablokolabs/nevertwice", font=font(40, "Bold"), fill=PURPLE)
    slides.append((im, 14))

    paths = []
    for i, (im, _) in enumerate(slides):
        p = FR / f"slide_{i:02d}.png"
        im.save(p)
        paths.append(p)
    pdf = OUT / "NeverTwice_slides.pdf"
    ims = [Image.open(p).convert("RGB") for p in paths]
    ims[0].save(pdf, save_all=True, append_images=ims[1:], resolution=150)

    # terminal replay of the shared run, inserted after the experiment slide
    lines = []
    for t in tr["shared"]:
        lines.append(f"[shared] {t['ticket']} {t['agent']:11} {t['issue']} #{t['occurrence']}  {t['outcome']} via {t['resolved_by']:7} "
                     f"steps={len(t['steps']):2} min={t['minutes']:3}" + (f"  reused {t['reused_memory']['by']}'s fix" if t.get("reused_memory") else ""))
    term_frames = []
    mono = ImageFont.truetype(MONO, 26)
    for k in range(4, len(lines) + 1, 2):
        im, d = base("The run, ticket by ticket: shared Meko datapack", "Recorded run")
        card(d, (110, 250, 1810, 980), fill=(8, 8, 12))
        shown = lines[max(0, k - 22):k]
        y = 275
        for ln in shown:
            col = LIME if "via memory" in ln else (ORANGE if "via human" in ln else FG)
            d.text((140, y), ln, font=mono, fill=col)
            y += 31
        p = FR / f"term_{k:02d}.png"
        im.save(p)
        term_frames.append(p)

    seq = []
    for i, (_, secs) in enumerate(slides):
        seq.append((paths[i], secs))
        if i == 4:  # after the experiment slide
            seq += [(p, 0.8) for p in term_frames]
            seq.append((term_frames[-1], 4))
    lst = FR / "list.txt"
    with lst.open("w") as f:
        for p, secs in seq:
            f.write(f"file '{p}'\nduration {secs}\n")
        f.write(f"file '{seq[-1][0]}'\n")
    mp4 = OUT / "NeverTwice_demo.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                    "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-crf", "20", "-movflags", "+faststart", str(mp4)], check=True)
    total = sum(s for _, s in seq)
    print(f"wrote {pdf} ({len(slides)} slides) and {mp4} (~{total:.0f}s)")


if __name__ == "__main__":
    main()
