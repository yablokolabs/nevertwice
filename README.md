# NeverTwice

**If one support agent fixed it yesterday, every agent knows it today.**

NeverTwice is a multi-agent support desk built on [Meko](https://github.com/yugabyte/meko), the context engine by YugabyteDB. Two tier-1 agents on different shifts share one Meko datapack. They search collective memory before solving, save only fixes that passed verification, learn from human escalations, and leave a trace for every decision.

ContextCon: Remember Everything, Theme 8: **Do More With Fewer Tokens**. The task is a real multi-agent support desk (the Never Solve It Twice scenario). We measure a baseline, measure the same agents with Meko, and keep quality equal: 40/40 tickets resolved in every setup.

## Result: same 40 tickets, three setups

| Setup | Resolved | Steps per repeat ticket | Minutes per repeat ticket | Context tokens per repeat ticket | Human escalations | Repeat tickets solved by another agent's fix |
|---|---|---|---|---|---|---|
| No memory (runbook search only) | 40/40 | 11.1 | 33.2 | 317 | 7 | 0 |
| Private memory per agent | 40/40 | 7.9 | 16.4 | 227 | 3 | 0 |
| **Shared Meko datapack** | **40/40** | **6.1** | **10.2** | **179** | **2** | **18** |

On repeat tickets, shared memory cuts handle time by 69%, steps by 45% and context tokens by 43% against runbook search alone. Escalations drop from 7 to 2: each issue that's not in a runbook goes to a human once, and the human's fix is reused after that. Private memory helps, but each shift still relearns what the other already fixed. The gap between orange and purple is the value of *collective* memory.

First-time tickets cost the same in every setup (about 37 minutes). That's expected: memory can't help with something nobody has seen yet.

- **Dashboard:** [`docs/index.html`](docs/index.html) (open locally): charts, the learning curve and four trace walkthroughs.
- **Demo video (2:51):** [`docs/media/NeverTwice_demo.mp4`](docs/media/NeverTwice_demo.mp4)
- **Slides:** [`docs/media/NeverTwice_slides.pdf`](docs/media/NeverTwice_slides.pdf)

## How it works

![NeverTwice architecture: two tier-1 agents share one local Meko datapack; one context_search per ticket over verified fixes and the runbook knowledge base; fixes are saved only after they verify](docs/media/architecture.png)

<sub>Diagram drawn with [diagram-design](https://github.com/cathrynlavery/diagram-design) (MIT); source SVG: [`docs/media/architecture.svg`](docs/media/architecture.svg).</sub>

Decision path for one ticket:

```
ticket ──► context_search (memory + knowledge base + past conversations, one call)
             │
             ├─ verified fix similar enough?  ──► run its check ──► confirmed ──► fix ──► verify ──► done
             │                                     (wrong recall costs one check, then fall back)
             ├─ runbook the knowledge base points to ──► checks in order ──► confirmed ──► fix ──► verify
             │                                                                               │
             └─ runbooks exhausted ──► human escalation ──► approved fix ──► verify ─────────┤
                                                                                             ▼
                                         memory_add (only if verified; metadata: check, fix, cause,
                                         category, approved_by, source ticket)
                                                     │
                       fixes reused 2+ times ──► memory_promote ──► collective memory + knowledge base
```

| Meko feature | How NeverTwice uses it |
|---|---|
| Datapack | One governed workspace shared by both shifts: runbooks, fixes, ticket conversations |
| Knowledge base | 6 runbooks uploaded with `knowledgebase_upload_file`, chunked by heading, hybrid-searched |
| `context_search` | The first call on every ticket: memory, knowledge base and past conversations together |
| `memory_add` with metadata | Verified fixes only, tagged with the diagnostic check, fix, cause, category, approver and ticket |
| Learnings and `memory_promote` | Fixes reused 2+ times graduate into the datapack's collective memory and knowledge base (9 promoted in the run) |
| Conversations | Every ticket is a Meko conversation with its plan (`conversation_add_message`) |
| Call log and traces | Every call is in Meko's call log; our trace records which memory, written by which agent, at what similarity, decided each fix |
| `datapack_metrics` | Meko's own efficiency numbers: `context_search` saved 89% of context tokens against sending the whole datapack |

**Human in the loop.** Nothing is written to memory unless verification passed. Fixes from the escalation desk are saved with `approved_by: senior-support (human)`, so agents and auditors can tell a human-approved fix from an agent-verified one.

**Why private memory isn't enough.** In the private setup each agent has its own datapack. Agent B meets the DKIM issue that agent A fixed an hour ago and works the whole runbook again. With the shared datapack, B's first `context_search` returns A's fix.

## The test set

`data/` holds a synthetic support world for "Ledgerly", an invoicing SaaS:

- `tickets.json`: 40 tickets from 9 root causes, each repeated 3 to 6 times in different words.
- `kb/*.md`: 6 runbooks (payments, email, accounting sync, login/SSO, PDF export, webhooks), 5 ordered checks each.
- `issues.json` and `ground_truth.json`: the hidden root causes. Agents never read these; they can only run a named diagnostic check and learn whether it confirms the cause. 2 causes (UPI AutoPay mandate caps, duplicate QuickBooks links) are in no runbook and need the human desk.

Handle time uses a fixed cost per action: check 4 min, runbook read 2, fix 3, verify 2, recall 1, escalation 45. Tokens are the text an agent puts in its context (about 4 characters a token), counted the same way for every setup.

## Run it

Requirements: Python 3.10+ (standard library only) and a local Meko. No API keys.

```sh
# 1. Install and start Meko (open source, Apache-2.0)
curl -fsSL https://mekodata.ai/install.sh | sh
meko start

# 2. Run the three setups and build the dashboard
python3 -m nevertwice.run          # writes results/metrics.json and results/traces/*.json
python3 -m nevertwice.report       # writes docs/index.html
```

`MEKO_URL` and `MEKO_TOKEN` point the client at another Meko (it defaults to `http://127.0.0.1:7777` and `meko token`). Each run makes fresh datapacks, so runs never mix. Open the Meko web UI (`meko ui`) to browse the shared datapack: the memory graph, promoted collective memories, the call log and each ticket's conversation.

## Code

| File | What |
|---|---|
| `nevertwice/meko.py` | A small Meko MCP client (JSON-RPC over HTTP, standard library) |
| `nevertwice/env.py` | The simulated world: hidden causes, diagnostic checks, the human escalation desk |
| `nevertwice/agent.py` | The tier-1 agent: search, recall, runbook, escalate, verify, save, trace |
| `nevertwice/run.py` | Runs the three setups, promotes reused fixes, collects Meko's metrics |
| `nevertwice/report.py` | Builds the dashboard |
| `scripts/make_media.py` | Renders the slides and demo video from the results (Pillow, ffmpeg) |

## Limits

The agents are deterministic policy agents, so every number above is reproducible and comes from the run, not from an LLM's mood. An LLM can draft the reply text or classify tickets; the memory loop doesn't depend on one. The world is synthetic, so the minutes are a cost model, not a field measurement.

## Licence

MIT. Built by Santhosh Balasa (Yabloko Labs).
