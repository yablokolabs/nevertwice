"""The simulated Ledgerly support world: hidden root causes, diagnostic checks and a human escalation desk.

Agents never read issues.json. They can only run a named check against a ticket and learn whether it
confirms the cause, which is how a real support engineer works: try a hypothesis, look, move on.
"""
from __future__ import annotations

import json
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"

# Minutes of agent or human time each action costs (used for handle-time estimates).
COST_MIN = {"kb_read": 2, "check": 4, "fix": 3, "verify": 2, "escalate": 45, "memory_recall": 1}


class World:
    def __init__(self):
        self.issues = json.loads((DATA / "issues.json").read_text())
        self.truth = json.loads((DATA / "ground_truth.json").read_text())
        self.tickets = json.loads((DATA / "tickets.json").read_text())

    def run_check(self, ticket_id: str, check: str) -> bool:
        return self.issues[self.truth[ticket_id]]["root_check"] == check

    def verify(self, ticket_id: str, check: str) -> bool:
        """After the fix for `check` is applied, does the customer's problem go away?"""
        return self.run_check(ticket_id, check)

    def human_desk(self, ticket_id: str) -> dict | None:
        """The human escalation desk: a senior engineer who knows causes the runbooks don't cover."""
        issue = self.issues[self.truth[ticket_id]]
        if "human_fix" not in issue:
            return None
        return {"check": issue["root_check"], "cause": issue["cause"], "fix": issue["human_fix"],
                "approved_by": "senior-support (human)"}
