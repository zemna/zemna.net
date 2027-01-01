---
title: "Long-Running AI Agents: Checkpoints, Timeouts & Recovery"
date: 2026-06-19T07:00:00+07:00
lastmod: 2027-01-01T09:15:00+07:00
draft: false
slug: "long-running-ai-agents-from-demos-to-production"
description: "Run long-running AI agents safely for hours with initializer/worker handoffs, crash-safe journals, nested token budgets, and deadline guards."
answer: "Safe long-running AI agents split planning from execution, commit verified progress to Git after each feature, and write a durable journal before external side effects so crashes never repeat finished work. Track four limits together: sandbox boundaries after directory changes, nested subagent token budgets, credential lifetimes, and API deadlines (OpenAI's 24h persistent reasoning clock counts both queue time and tool waits)."
topics: ["ai-agents", "software-engineering", "devops", "llm"]
tags: ["coding-agents", "long-running-agents", "sandbox", "token-budget", "crash-recovery", "mcp"]
cover: /covers/long-running-agents.png
seo:
  primaryQuery: "long running agents"
  secondaryQueries:
    - "long-running ai agents"
    - "long running AI agents production"
    - "long running agents crash recovery"
---

A five-minute coding agent fails loudly when it gets stuck. A multi-hour agent fails quietly: it runs out of context mid-feature, restarts and repeats an external API call, drifts outside its working directory after `cd`, or burns the budget inside nested subagents while the parent run still looks green.

Running an AI agent safely for hours is an orchestration problem, not a bigger-prompt problem. You need explicit handoff artifacts between sessions, idempotent crash recovery before side effects, hard boundaries that survive sub-shells and subagents, and per-turn timing logs that separate network wait from token cost.

*Updated on January 1, 2027: consolidated earlier updates into one production reference, fixed a bug in the nested-budget snippet so child charges enforce the root limit immediately, re-verified official OpenAI, Anthropic, and Codex CLI docs, and ran all five guard scripts locally on Python 3.12.3 and Bash.*

<!--more-->

## How do you structure a long-running AI agent across sessions?

Any task that outlives one context window turns into engineers working in shifts: each new session starts with no memory of the previous one. Anthropic's engineering write-up on long-running agent harnesses documents four recurring failures when you leave one agent to improvise across sessions: trying to one-shot too much, leaving broken or undocumented state, declaring victory before the app works, and burning each fresh session rediscovering how to boot the project. [Source: https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents]

Their documented fix is a two-role harness:

1. **Initializer agent (first run only):** reads the specification and sets up the workspace scaffolding — an `init.sh` startup script, a `claude-progress.txt` log, a structured JSON feature list with end-to-end test descriptions, and an initial Git commit. [Source: https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents]
2. **Coding / worker agent (every subsequent run):** reads the progress file and feature list, works on **only one feature at a time**, verifies the feature end-to-end, updates the progress log, and commits clean state to Git before ending the shift. [Source: https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents]

Two details from that harness matter most in production:

- **Git commits are the recovery unit, not chat transcripts.** Keep the agent on a feature branch and require one commit per verified step. When step 7 breaks the build, you `git revert` or `git bisect` instead of re-reading a 400-turn transcript.
- **Verify outside the agent's unit tests.** Anthropic notes that agents checking work only with unit tests or `curl` against a dev server missed broken user flows; giving the agent browser automation (such as a Puppeteer MCP server) to test as a human user caught bugs the code alone hid. [Source: https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents]

## Crash recovery and the 24-hour clock

Multi-hour API runs change who owns the clock and what happens when your worker process restarts. OpenAI's persistent reasoning guide (beta, Responses API) lets `gpt-6.3-astra` run asynchronously on a single task for up to a day when you set `reasoning.experimental.persistent.deadline` to `"24h"` (the only supported value), include the hosted `clock` tool, and leave reasoning effort unset. [Source: https://developers.openai.com/api/docs/guides/persistent-reasoning]

Three documented rules apply before you let an unattended worker touch production systems:

1. **Queue time and tool-wait time both count toward the deadline.** In background mode, time spent waiting in the queue counts against the deadline, and time spent waiting for your tools counts too. If the model calls a tool in your app at hour 23 and you return the result at hour 25, the API rejects the request with HTTP `400`. Setting `"24h"` again at the top level does not renew the window; you must send the tool result followed by a `configuration_update` item in the same `input` array. Mid-turn steering messages do not extend the deadline either (a steering message arriving after the turn finishes starts a new turn with a fresh 24-hour window). [Source: https://developers.openai.com/api/docs/guides/persistent-reasoning]
2. **Credentials do not get extended.** For an authenticated remote MCP server, OpenAI states that you must send a current access token in the MCP tool's `authorization` field on every new Responses request (including ones using `previous_response_id`), because the API does not store that field and a reasoning deadline does not extend the token's lifetime. [Source: https://developers.openai.com/api/docs/guides/persistent-reasoning] Check your shortest-lived OAuth or API token before starting a long run (see [Your Overnight Agent Job Has a Login With an End Date](/blog/agent-job-login-has-an-end-date/)).
3. **Journal before external side effects.** If your worker crashes after calling an external API (sending mail, issuing an invoice, triggering a deploy) but before saving the tool output, a naive retry executes the side effect twice. OpenAI's recovery rule is explicit: record the operation and its `call_id` in durable storage **before** running the function, save the result when it completes, reuse the saved result as `function_call_output` with the same `call_id` on recovery, and if no result was saved, check the outcome in the external system before retrying. [Source: https://developers.openai.com/api/docs/guides/persistent-reasoning]

### Guard 1: Check the absolute UTC deadline before returning a slow tool result

The API returns the cutoff as an absolute UTC timestamp in a `reasoning_deadline` output item. Check remaining time before submitting a slow tool output so your worker attaches `configuration_update` instead of hitting an unexpected HTTP `400`:

```python
from datetime import datetime

output_items = [
    {"type": "reasoning_deadline", "deadline": "2026-12-08T14:00:00Z", "reason": "activated"},
]


def parse_utc(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def check_deadline(items: list[dict], now_utc: str) -> str:
    deadlines = [i["deadline"] for i in items if i["type"] == "reasoning_deadline"]
    left = parse_utc(deadlines[-1]) - parse_utc(now_utc)  # newest deadline wins
    if left.total_seconds() >= 0:
        return f"ok ({left} left)"
    return f"expired by {-left} (expect HTTP 400; send configuration_update)"


print("hour 23:", check_deadline(output_items, "2026-12-08T13:00:00Z"))
print("hour 25:", check_deadline(output_items, "2026-12-08T15:00:00Z"))
```

### Guard 2: Write-ahead journal for crash-safe external side effects

Treat any long-running agent that mutates an external system like a queue worker. Flush and `fsync` intent to a durable log before calling the external side effect, and verify external state on restart when a `call_id` has an intent row but no saved result:

```python
import json
import os
from pathlib import Path
from typing import Optional


def run_with_journal(
    work_dir: Path,
    call_id: str,
    invoice_id: str,
    crash_before_save: bool = False,
) -> str:
    outbox = work_dir / "outbox.log"
    journal = work_dir / "journal.jsonl"

    def read_journal() -> dict[str, Optional[str]]:
        rows: dict[str, Optional[str]] = {}
        if journal.exists():
            for line in journal.read_text(encoding="utf-8").splitlines():
                row = json.loads(line)
                rows[row["call_id"]] = row.get("result")
        return rows

    def append_journal(cid: str, result: Optional[str] = None) -> None:
        with journal.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"call_id": cid, "result": result}) + "\n")
            f.flush()
            os.fsync(f.fileno())

    def sent_already(inv: str) -> bool:
        return outbox.exists() and f"sent {inv}\n" in outbox.read_text(encoding="utf-8")

    rows = read_journal()
    if rows.get(call_id):
        return f"reused {rows[call_id]}"
    if call_id in rows and sent_already(invoice_id):
        append_journal(call_id, f"sent:{invoice_id}")
        return f"recovered from external check: sent:{invoice_id}"
    if call_id not in rows:
        append_journal(call_id, None)  # durable intent BEFORE side effect

    with outbox.open("a", encoding="utf-8") as f:
        f.write(f"sent {invoice_id}\n")

    if crash_before_save:
        raise RuntimeError("process killed before saving result")

    append_journal(call_id, f"sent:{invoice_id}")
    return f"sent:{invoice_id}"
```

**Limitation:** this pattern requires either an idempotency key on the downstream API or a read endpoint that can answer "did this change already happen?". If the external system has neither, do not auto-retry an unfinished `call_id` — halt and require human confirmation.

## Boundaries that silently drift during long runs

Even when a session never crashes, three operational boundaries routinely drift over hours of work. OpenAI's Codex CLI `rust-v0.151.0` release notes capture all three as concrete production fixes, and ChatGPT's long-running work docs confirm that starting a goal keeps the same sandbox and approval policy and pauses when a decision is needed. [Source: https://github.com/openai/codex/releases/tag/rust-v0.151.0] [Source: https://learn.chatgpt.com/docs/long-running-work]

### 1. Working directory changes (`cd`) and symlink escapes

Codex CLI `rust-v0.151.0` specifically fixed a bug to preserve restored permission profiles across TUI turns and prevent `/cd` from weakening sandbox restrictions. [Source: https://github.com/openai/codex/releases/tag/rust-v0.151.0] In monorepos, agents naturally `cd` into subdirectories to run package scripts. Pair your real OS sandbox with a deterministic tripwire that resolves symlinks (`pwd -P`) and fails non-zero if `cwd` escapes the Git root:

```bash
#!/usr/bin/env bash
# scripts/assert-sandbox-after-cd.sh
set -euo pipefail

SANDBOX_ROOT="$(git rev-parse --show-toplevel)"
TARGET="${1:-.}"

cd "$TARGET"
CWD="$(pwd -P)"
ROOT="$(cd "$SANDBOX_ROOT" && pwd -P)"

case "$CWD/" in
  "$ROOT"/*) ;;
  *)
    echo "SANDBOX_FAIL cwd=$CWD root=$ROOT" >&2
    exit 2
    ;;
esac

echo "SANDBOX_OK cwd=$CWD root=$ROOT"
```

**Limitation:** a shell check is an audit guard, not a kernel sandbox. Use OS-level isolation (containers, `bubblewrap`, or vendor sandbox modes) to enforce filesystem and network rules, and run this script as a CI or wrapper assertion.

### 2. Nested subagent token budgets

Long-running workflows frequently spawn helper subagents for search, shell execution, or review. Codex CLI `rust-v0.151.0` added a fix so nested subagent token usage counts toward root goal budgets. [Source: https://github.com/openai/codex/releases/tag/rust-v0.151.0] ChatGPT's long-running work docs also warn that Persistent mode can use substantially more tokens on some tasks (reaching usage limits sooner), although **Resting** between checks uses no model tokens. [Source: https://learn.chatgpt.com/docs/long-running-work]

If you build your own harness, a parent budget check is useless if a subagent can exceed the cap without notifying its parent. Wire every child budget directly to its `parent` so the exact child call that breaks the root ceiling raises immediately:

```python
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class TokenBudget:
    label: str
    limit_tokens: int
    used_tokens: int = 0
    parent: Optional["TokenBudget"] = None
    children: list["TokenBudget"] = field(default_factory=list)

    def spawn(self, label: str, limit_tokens: int) -> "TokenBudget":
        child = TokenBudget(label=label, limit_tokens=limit_tokens, parent=self)
        self.children.append(child)
        return child

    def total_used(self) -> int:
        return self.used_tokens + sum(c.total_used() for c in self.children)

    def _check_chain(self) -> None:
        if self.total_used() > self.limit_tokens:
            raise RuntimeError(
                f"{self.label} over budget: {self.total_used()} > {self.limit_tokens}"
            )
        if self.parent is not None:
            self.parent._check_chain()

    def charge(self, tokens: int) -> None:
        if tokens < 0:
            raise ValueError("tokens must be >= 0")
        self.used_tokens += tokens
        self._check_chain()
```

### 3. Rewritten MCP tool payloads

Codex CLI `rust-v0.151.0` also introduced extension hooks that can inspect or replace MCP tool results before they reach the model. [Source: https://github.com/openai/codex/releases/tag/rust-v0.151.0] Secret redactors and payload trimmers are useful, but silent truncation can make an agent act on incomplete data. Hash both the raw bytes returned by the MCP server and the bytes handed to the model (`hashlib.sha256`), and flag `rewritten = (raw != seen)` in your run log so a reviewer can distinguish intentional redaction from dropped rows.

## Why long runs slow down: latency vs. token bill

A multi-hour agent often feels noticeably slower by hour three. Before swapping models or changing prompts, check whether you have a **request-upload latency problem** or a **context-growth billing problem**.

Without server-side threading, every turn of an agent loop re-uploads the entire conversation history. Anthropic introduced **message threads** (beta) for the Messages API so subsequent turns send only new messages plus the previous response `id`. Anthropic reports that with message threads on by default for most Claude Code users, requests with 500k to 1M tokens see median time to first token (TTFT) drop by about **35%**. [Source: https://claude.com/resources/articles/message-threads] That 35% is Anthropic's published figure for its own traffic, not a local measurement.

The operational catch matters just as much as the speed-up:

- **Token usage and pricing do not drop.** Anthropic states that Claude still reads the full conversation on every turn, so token usage stays the same, and threads do not change pricing or rate limits. [Source: https://claude.com/resources/articles/message-threads] [Source: https://platform.claude.com/docs/en/build-with-claude/message-threads]
- **Threads expire quickly.** Claude Platform docs advise planning for a thread to expire **5 minutes** after the last stored response (at most **1 hour**). Continuing an expired thread returns HTTP `404` (`thread_not_found`), which requires replaying the full conversation. [Source: https://platform.claude.com/docs/en/build-with-claude/message-threads]
- **Your app remains the source of truth.** Keep your own copy of every message and build the replay path from day one; no response tells you whether the turn was stored. [Source: https://platform.claude.com/docs/en/build-with-claude/message-threads]
- **Compliance and feature exclusions apply.** Message threads are **not ZDR eligible** and **not HIPAA eligible**, and do not support Message Batches, token counting, or compaction on demand. [Source: https://platform.claude.com/docs/en/build-with-claude/message-threads]

Log two metrics per turn — seconds to first token and billed input tokens — to diagnose slowness cleanly:

| Observed pattern | Likely bottleneck | First action |
| --- | --- | --- |
| High TTFT, flat billed input tokens | Upload / request latency | Check whether full history is re-sent every turn (or enable threads if eligible) |
| Normal TTFT, steadily rising billed input tokens | Unbounded context growth | Compact history, scope tool outputs, or hand off to a fresh worker session |
| One slow turn after an idle pause, then fast | Thread expiry (`404` replay) | Expected after a 5+ minute pause; verify your replay handler works cleanly |

## What we tested — and what we did not

On January 1, 2027, we ran all five guard scripts above locally on Linux with Python 3.12.3 and Bash:

![Five long-running agent guards tested locally on Python 3.12.3 and Bash showing sandbox rejection, nested token budget enforcement, crash-safe journal recovery, deadline math, and MCP SHA-256 rewrite audit](/img/long-running-agents-guards.png)

- **Tested locally:**
  1. `assert-sandbox-after-cd.sh` returned `exit 0` (`SANDBOX_OK`) for `.` and `apps/api`, and `exit 2` (`SANDBOX_FAIL`) for both `..` and a symlink (`apps/escape-link`) pointing outside the Git root.
  2. `TokenBudget` (`run-104`, limit `1000`) charged `150` on the root and `900` on `search-subagent`, raising `RuntimeError: run-104 over budget: 1050 > 1000` immediately on the child charge.
  3. `run_with_journal` crashed before saving the result and restarted: **1 real send** (`recovered from external check: sent:INV-1001`) with the journal versus **2 real sends** without it.
  4. `check_deadline` evaluated OpenAI's documented `reasoning_deadline` timestamp (`2026-12-08T14:00:00Z`): `1:00:00 left` at hour 23 versus `expired by 1:00:00` at hour 25.
  5. SHA-256 MCP payload audit flagged `rewritten=True` with distinct digests (`0a1952e4361b` raw vs `7324573ea705` seen) when a row was dropped.
- **Not tested in this run:** a live 24-hour OpenAI Persistent Reasoning API request, live Anthropic message-thread TTFT benchmarks, and kernel-level sandboxes (`bubblewrap`/Docker).

{{< field-note title="Field note" >}}
Pair these run-level guards with process-level timeouts and artifact checks. If an agent hangs mid-stream or exits `0` without updating its output file, checkpoints alone will not wake you up — see [AI Agent Zombie Detection: Catch Frozen Backends](/blog/your-ai-agent-pipeline-has-no-zombie-detection-heres-how-to-add-it/).
{{< /field-note >}}

## Production checklist before an unattended run

1. **Split setup from execution:** keep an initializer (`init.sh`, progress log, feature JSON) separate from the single-feature worker loop, and require a Git commit per verified feature.
2. **Add a write-ahead journal for side effects:** persist `call_id` before any external mutation and check external state before retrying after a crash.
3. **Track wall-clock and credential expiry:** record the UTC deadline (including queue and tool-wait time) and verify that no OAuth or MCP token expires before the job ends.
4. **Enforce sandbox and nested budgets in code:** assert `pwd -P` stays inside the repo root after `cd`, and roll every subagent's token spend up to the root budget immediately.
5. **Audit tool rewrites:** hash raw vs. model-visible MCP payloads when extensions filter or redact output.
6. **Log TTFT and billed input tokens per turn:** separate upload latency from context bloat before changing models or plans.

## Further reading

- [Anthropic — Effective harnesses for long-running agents](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)
- [OpenAI API Docs — Persistent reasoning (beta)](https://developers.openai.com/api/docs/guides/persistent-reasoning)
- [ChatGPT Learn — Long-running work (Persistent mode & sandboxes)](https://learn.chatgpt.com/docs/long-running-work)
- [Anthropic — Make long-running agents faster with message threads](https://claude.com/resources/articles/message-threads)
- [Claude Platform Docs — Message threads](https://platform.claude.com/docs/en/build-with-claude/message-threads)
- [OpenAI Codex CLI `rust-v0.151.0` release notes](https://github.com/openai/codex/releases/tag/rust-v0.151.0)
- [AI Agent Zombie Detection: Catch Frozen Backends](/blog/your-ai-agent-pipeline-has-no-zombie-detection-heres-how-to-add-it/)
- [Your Overnight Agent Job Has a Login With an End Date](/blog/agent-job-login-has-an-end-date/)
- [claude -p Exit Code 0 but Nothing Happened: How to Catch It](/blog/claude-p-exit-0-skipped-step/)
- [A Green Cron Exit Is Not a Finished Job](/blog/a-green-cron-exit-is-not-a-finished-job/)
- [AI Agent Operations hub](/ai-agent-operations/)
