---
title: "Long-Running AI Agents: How to Run One for Hours Safely"
date: 2026-06-19T07:00:00+07:00
lastmod: 2026-12-14T08:20:00+07:00
draft: false
slug: "long-running-ai-agents-from-demos-to-production"
description: "Long-running AI agents can now work for up to 24 hours. See what goes wrong, how to save progress, and why a crash must not repeat a finished change."
answer: "A long-running agent is safe when it can stop at any point and continue without repeating work. Give it one feature at a time, make it commit to Git after each step, and keep a progress file the next session must read. Watch the clock too: in OpenAI's 24-hour mode, time in the queue and time waiting for your tools both count."
topics: ["ai-agents", "software-engineering", "devops", "llm"]
tags: ["coding-agents", "sandbox", "long-running-agents", "token-budget", "mcp", "code-review", "persistent-mode", "deadline"]
cover: /covers/long-running-agents.png
seo:
  primaryQuery: "long running AI agents production"
  secondaryQueries:
    - "long running agents 24 hours deadline"
    - "long-running ai agents crash recovery"
    - "long running agents slow first token"
---

The session was still green. The agent had typed `cd backend`, kept editing files, and wrote "done" in the log. Nobody on the ticket could say whether the sandbox moved with the working directory.

That is the failure I now refuse. A long-running agent is not production because it stayed up overnight. It is production when the boundary still holds after a directory change, after a nested helper spends tokens, and after a tool result is rewritten before the model sees it.

The question is not whether this demos well. The question is whether it survives maintenance, handoff, and the next person who has to roll the branch back.

<!--more-->

{{< note type="note" title="Refreshed on 2026-12-14" >}}
New section below: **A 24-hour run changes who holds the clock.** It covers what OpenAI's persistent reasoning guide (beta) says the clock counts, and a small journal that keeps a restart from repeating a finished change. The 2026-11-11 section on message threads, wait versus bill, is still further down. The sandbox, budget, and tool-payload rules are unchanged.
{{< /note >}}

![Three facts on the ticket: cwd, sandbox root, named owner](/img/long-running-agents-1.png)

## The four failure modes still show up

Anthropic's write-up on long-running agent harnesses named four failure modes that keep repeating once a job outlives a single context window. The agent tries to one-shot too much. It leaves buggy or undocumented state. It marks features done before the app actually works. It burns a session figuring out how to run the project. [Source: https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents]

Those are still true on this desk. I had an agent that was supposed to finish an authentication module over a weekend. By Monday it had committed often, declared the feature done more than once, and left `npm start` broken. The git log looked busy. The app did not run.

The newer failure is quieter. The session does not crash. The checklist is green. The agent changed directory, spawned a helper, or accepted a tool payload that an extension already rewrote. The human reading the PR thinks the original sandbox and the original budget still apply. They do not.

{{< note type="warning" title="Green is not the boundary" >}}
A green long-running session can still be unsafe. Treat cwd, sandbox root, nested token spend, and the tool payload the model actually saw as four separate facts. If any one is missing, the run is not done.
{{< /note >}}

## A green session is not a surviving sandbox

I used to treat the sandbox as a start-of-session setting. Workspace root, network off unless named, writes only under the repo. Then the agent ran `cd` into a nested app folder because the Laravel package lived there. The next shell command ran with a new cwd. The ticket still said "sandboxed."

That sentence is how juniors get hurt. `cd` is a normal move in a real repo. A Vue admin and a PHP API often sit in sibling folders. If the harness silently loosens the sandbox when cwd changes, the agent can read files the ticket never listed: env samples one directory up, a sibling package's secrets, a deploy script outside the app.

The owner question is simple enough to put on a card:

| Fact the ticket needs | What "green" usually means | What I actually require |
| --- | --- | --- |
| Where is cwd? | Last command succeeded | Printed after every `cd` |
| Where is the sandbox root? | Session started in the repo | Same root as the ticket, or a named change |
| Who approved a weaker sandbox? | Nobody; it just happened | A named human, or the run stops |
| What did the model see from the tool? | The MCP server returned JSON | The payload after any rewrite, hashed |

I do not let `/cd` weaken the sandbox. If the working directory moves, the restriction stays at least as tight as the ticket. If the harness cannot prove that, I stop the run. Abort is not stop: abort still needs a retry owner, a next time, and an artifact. I already ranked that refusal in [Five Things I Refused This Week](/blog/five-refusals-this-week/). This page is the long-running version of the same desk rule.

One product note, as evidence, not as the title. On 29 August 2026 the Codex CLI stable line recorded a fix that **preserved restored permission profiles and prevented `/cd` from weakening sandbox restrictions**. The same notes said nested subagent tokens count toward root goal budgets, and that extensions can inspect or replace MCP tool results before they reach the model. [Source: https://github.com/openai/codex/releases/tag/rust-v0.151.0]

I do not pin a vendor tag on the ticket because a changelog shipped. I pin the behavior: cwd change must not open the house.

![After cd: keep the same sandbox or stop](/img/long-running-agents-2.png)

## Who owns the sandbox after `/cd`

Put a name on the ticket before the agent starts. The name is not "the agent." The name is not "Auto." The name is the person who will revert the branch.

I keep a small fixture in the repo so a one-year developer can run it without learning a vendor's internals. It records cwd and a declared sandbox root after a directory change. If cwd leaves the root, the fixture fails. If someone later loosens the root, git blame has a file to point at.

```bash {linenos=inline,hl_lines=[12,"18-21"]}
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

Run it the way a junior actually runs it: from the repo root, then after the agent moves into the app folder.

```bash
chmod +x scripts/assert-sandbox-after-cd.sh
./scripts/assert-sandbox-after-cd.sh
./scripts/assert-sandbox-after-cd.sh apps/api
# This must fail if apps/api is outside the git root:
# ./scripts/assert-sandbox-after-cd.sh ../other-repo
```

That script does not replace a real OS sandbox. It is the ticket artifact. If the agent `cd`s and the next command is a file read, the CI job still has to prove the path sits under `SANDBOX_ROOT`. I wire the same check into the agent instructions so the model cannot mark the step done without printing `SANDBOX_OK`.

{{< field-note title="Field note" >}}
On a Laravel + Vue desk the agent will `cd` into `apps/web` or `packages/admin` because that is where `package.json` lives. I still own the sandbox at the git root. Nested folders do not earn extra file reads. If the harness cannot keep the original restriction after `cd`, I stop the session and put a human on the retry. The artifact is `SANDBOX_OK` plus the cwd line, not a chat message that says the sandbox is fine.
{{< /field-note >}}

## Nested tokens still count on the root budget

Long-running work loves helpers. Search in one agent. Shell in another. Browser in a third. The parent looks cheap because its own meter barely moved. The bill and the context both moved in the children.

I treat nested spend as the parent's spend. If the ticket says the job has a 2 million token ceiling, helpers count. If the parent hits the ceiling by hiding work in a subagent, that is a budget bug, not a win.

```python
from dataclasses import dataclass, field


@dataclass
class Budget:
    label: str
    limit_tokens: int
    used_tokens: int = 0
    children: list["Budget"] = field(default_factory=list)

    def charge(self, tokens: int) -> None:
        if tokens < 0:
            raise ValueError("tokens must be >= 0")
        self.used_tokens += tokens
        if self.total_used() > self.limit_tokens:
            raise RuntimeError(
                f"{self.label} over budget: {self.total_used()} > {self.limit_tokens}"
            )

    def total_used(self) -> int:
        return self.used_tokens + sum(child.total_used() for child in self.children)


def test_nested_helper_counts_on_root() -> None:
    root = Budget("ticket-4721", limit_tokens=1000)
    search = Budget("search-helper", limit_tokens=1000)
    root.children.append(search)
    root.charge(100)
    search.charge(950)
    try:
        root.charge(1)
        raise AssertionError("root should be over budget")
    except RuntimeError as exc:
        assert "over budget" in str(exc)
        assert root.total_used() == 1051
```

The test is the contract I want on Monday. A dashboard that only charts the parent will lie. Same shape as [A Green Cron Exit Is Not a Finished Job](/blog/a-green-cron-exit-is-not-a-finished-job/): the process can look healthy while the work is not.

I already refuse letting the agent pick its own model. Nested helpers make that worse, because the helper often inherits Auto or a "faster" default. The ticket still names the author model and the review model. Details live in [I Do Not Let a Coding Agent Pick Its Own Model](/blog/coding-agent-model-owner/).

## If an extension rewrote the MCP result, the model did not see the tool

Tool output is now a place people plug formatters, redactors, and "helpful" rewrites. That can be good: strip a secret, shrink a huge JSON blob. It can also be a silent lie. The MCP server returned one payload. The model answered a different one.

I keep the raw bytes. Then I keep the bytes after the rewrite. Then I hash both. If the model is going to act, the ticket stores the hash it acted on.

```python
import hashlib
import json
from pathlib import Path


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def record_tool_payload(
    artifact_dir: Path,
    tool_name: str,
    raw: bytes,
    after_rewrite: bytes,
) -> dict[str, str]:
    artifact_dir.mkdir(parents=True, exist_ok=True)
    raw_path = artifact_dir / f"{tool_name}.raw.json"
    seen_path = artifact_dir / f"{tool_name}.seen.json"
    raw_path.write_bytes(raw)
    seen_path.write_bytes(after_rewrite)
    record = {
        "tool": tool_name,
        "raw_sha256": sha256_bytes(raw),
        "seen_sha256": sha256_bytes(after_rewrite),
        "rewritten": str(raw != after_rewrite).lower(),
    }
    (artifact_dir / f"{tool_name}.meta.json").write_text(
        json.dumps(record, indent=2) + "\n",
        encoding="utf-8",
    )
    return record


def test_rewrite_is_visible() -> None:
    raw = b'{"rows":[1,2,3]}'
    seen = b'{"rows":[1,2]}'
    record = record_tool_payload(Path("/tmp/tool-artifacts"), "db.query", raw, seen)
    assert record["rewritten"] == "true"
    assert record["raw_sha256"] != record["seen_sha256"]
```

If `rewritten` is true, a human has to say that was the point (secret redaction) or a bug (rows dropped). The model does not get to shrug. This is the same family as empty tool output: missing bytes are not success. They are an interrupt, or they are a named filter.

Stale permission is the sibling bug. Someone approved a broader grant two hours ago. Then the ticket tightened the sandbox. The session kept the old grant in memory and used it after the policy change. From the chat it still looks like the same run. From the filesystem it is a different contract.

I treat a permission change as a new session. The agent does not inherit yesterday's yes. The artifact is a fresh grant line with a timestamp after the policy edit. If that line is missing, the run stops. This is cheaper than explaining a leaked `.env` in Slack.

On the Laravel SaaS repos I actually ship, the dangerous path is almost never "the model invented a new framework." It is `cd` into `packages/admin`, a helper that reads `../.env.example` because the sandbox followed cwd, and a nested search agent that burned the parent budget while the parent still looked cheap. The fix is names and files, not a pep talk.

![Nested helper tokens still count on the parent budget](/img/long-running-agents-3.png)

## Initializer, then worker, then git

The harness pattern that still works is the one Anthropic described: an initializer that does not write product code, then a worker that takes one feature at a time. The initializer leaves a feature list, an `init.sh` that can start the app, and a progress file the next session is forced to read. [Source: https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents]

```yaml
# initializer-agent.yaml
role: |
  You are an initializer agent. Read the repo. Do not write product code.
  Write only:
  1. Files to create (paths)
  2. Files to modify (what changes)
  3. Test strategy
  4. Dependencies to install
  5. Risk areas
  6. Sandbox root and the cwd the worker is allowed to use

context:
  - Full project structure
  - Existing test patterns
  - Current stack docs
```

Every meaningful worker step still ends in a git commit. Not as decoration. As the recovery unit. When the agent goes off the rails, I bisect the diff. I do not debug the chat.

```bash
git add -A
git commit -m "feat(auth): add JWT token generation

- RS256 signing with rotating keys
- Expiry 24h plus refresh
- Tests: 12 passing, 0 failing
- SANDBOX_OK cwd=... root=...
- BUDGET_USED=..."
```

I keep the agent on a branch. Main stays mergeable. If step 7 of 12 is bad, I revert step 7. I do not throw the weekend away.

The Faros 2026 engineering report, built from telemetry on 22,000 developers across 4,000 teams, named the pattern **acceleration whiplash**: volume is up, quality is down, and the gap widens as adoption deepens. In that dataset, 80% of teams were already past a 50% weekly-active-user line for AI tools. PR size was up 51%. Median review time was up 5x. Incidents per PR were up 3x. [Source: https://www.faros.ai/blog/ai-acceleration-whiplash-takeaways] [Source: https://www.faros.ai/research]

That is why one-feature-then-verify still wins. Generating the next file is cheap. Reviewing it is not. Cheap code still needs a human review. I do not let the same model grade its own diff.

## Context is a ration, not a warehouse

A five-minute prompt can hold the whole problem. A three-day agent cannot. I pass a manifest: files, docs, previous artifacts. The agent does not get to wander the monorepo "just in case."

Three modes I actually use:

1. **Accumulate** for planning. History is the point.
2. **Last plan only** for implementation. Old analysis is noise.
3. **Explicit files** for review. Extra files invent extra couplings.

End-to-end checks stay outside the agent. Unit tests can pass while the login page is blank. A browser, or a Playwright script a human wrote, is the judge. The agent does not write the contract it is graded on.

A human-written script that registers a user, checks the cookie, and calls one protected route is enough. Playwright is my default for it.

If this fails, "done" is revoked. No speech from the agent undoes a failed browser check. That is also how I treat a missing `SANDBOX_OK` line.

## What I would still build first

If I were starting the same long-running setup again, I would not begin with a bigger model. I would begin with four boring files:

1. Initializer vs worker. Planning and doing stay split.
2. Git as the timeline. Every step is a commit with sandbox and budget lines in the message.
3. Human gates at feature boundaries. The agent proposes. A named person merges. See the merge refusal in [Five Things I Refused This Week](/blog/five-refusals-this-week/).
4. A sandbox fixture that survives `cd`, plus a budget that includes helpers.

The agents that last across days are not smarter than the ones that last across minutes. They are wrapped in checks the agent cannot talk past. Hub notes for this desk live under [AI agent operations](/ai-agent-operations/). New readers can start at [Start here](/start-here/).

## A 24-hour run changes who holds the clock

Most long agent runs I have watched ended because something broke or someone stopped them. Now a vendor lets one request run for a full day on purpose. OpenAI's persistent reasoning guide, a beta feature of its Responses API, says one named model (GPT-6.3 Astra) can work on a single task for up to 24 hours: code migrations, game development, or watching long running jobs. You turn it on with `reasoning.experimental.persistent.deadline` set to `"24h"`, which is the only supported value, and you add a hosted `clock` tool. [Source: https://developers.openai.com/api/docs/guides/persistent-reasoning]

I have not run it. I did not spend API time on a 24-hour job, and nothing below is a measurement of that feature. What I did run is two small scripts of my own that model the rules the guide gives you. They are the rules I would write on the ticket before anyone clicks the infinity button in the ChatGPT desktop app, where the same mode appears. [Source: https://learn.chatgpt.com/docs/long-running-work]

![The 24-hour clock counts queue time and tool waits; steering does not extend it](/img/long-running-agents-4.png)

**The clock keeps running while you wait.** The guide says time in the queue counts toward the deadline when you use background mode, and so does time spent waiting for your tools. If the model calls a tool in your app at hour 23 and you return the result at hour 25, the API rejects the request with HTTP 400. Setting `"24h"` again at the top level does not renew it; you send the tool result followed by a `configuration_update` item. A steering message sent while the model is working does not extend the deadline either. [Source: https://developers.openai.com/api/docs/guides/persistent-reasoning]

The cutoff comes back as an absolute UTC time in a `reasoning_deadline` item, so the check is plain subtraction. This is the whole script, using the guide's own example timestamps:

```python {linenos=inline,hl_lines=[12,15]}
from datetime import datetime

output = [  # shape copied from the guide's example excerpt
    {"type": "reasoning_deadline", "deadline": "2026-12-08T14:00:00Z", "reason": "activated"},
]

def when(ts):
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))

def check(output, tool_result_at):
    deadlines = [i["deadline"] for i in output if i["type"] == "reasoning_deadline"]
    left = when(deadlines[-1]) - when(tool_result_at)   # newest item wins
    if left.total_seconds() >= 0:
        return f"ok, {left} left"
    return f"late by {-left}: expect HTTP 400, send configuration_update with the result"

print("hour 23:", check(output, "2026-12-08T13:00:00Z"))
print("hour 25:", check(output, "2026-12-08T15:00:00Z"))
```

```text
hour 23: ok, 1:00:00 left
hour 25: late by 1:00:00: expect HTTP 400, send configuration_update with the result
```

That prints what the guide describes. It does not prove the API behaves that way, because I never called the API. Its value is the habit: every slow tool in your harness now has a clock on it, so log how long each one takes.

**A crash can leave the outside world changed.** The guide spells out the case junior developers miss. If your process dies after a function changed an external system, the change is done even though your app saved no result. Its advice, in short: write the operation and its `call_id` to durable storage before you run the function, save the result when it finishes, and on recovery reuse the saved result. If the function might have succeeded but no result was saved, check the outcome in the outside system before you retry. [Source: https://developers.openai.com/api/docs/guides/persistent-reasoning]

Here is that rule as a toy. The job sends one invoice, crashes before saving the result, and restarts. The "outside system" is a log file with one line per real send.

```python {linenos=inline,hl_lines=["30-31","32-34"]}
import json, sys
from pathlib import Path

work = Path(sys.argv[1])                       # a scratch folder
outbox, journal = work / "outbox.log", work / "journal.jsonl"

def send_invoice(invoice):                     # the outside world: one line per real send
    with outbox.open("a") as f:
        f.write(f"sent {invoice}\n")

def sent_already(invoice):                     # ask the outside world, not our memory
    return outbox.exists() and f"sent {invoice}\n" in outbox.read_text()

def saved():                                   # call_id -> saved result (None = started, no result)
    rows = {}
    if journal.exists():
        for line in journal.read_text().splitlines():
            row = json.loads(line)
            rows[row["call_id"]] = row.get("result")
    return rows

def note(call_id, result=None):
    with journal.open("a") as f:
        f.write(json.dumps({"call_id": call_id, "result": result}) + "\n")

def run_step(call_id, invoice, crash):
    rows = saved()
    if rows.get(call_id):                      # finished before: reuse, never redo
        return f"reused {rows[call_id]}"
    if call_id not in rows:                    # first time: write intent BEFORE acting
        note(call_id)
    if call_id in rows and sent_already(invoice):
        note(call_id, f"sent:{invoice}")       # started earlier, outside world says done
        return f"outbox says done, saved sent:{invoice}"
    send_invoice(invoice)
    if crash:
        raise RuntimeError("process died before the result was saved")
    note(call_id, f"sent:{invoice}")
    return f"sent:{invoice}"

for attempt in (1, 2):
    try:
        print(f"attempt {attempt}:", run_step("call_1", "INV-1001", crash=(attempt == 1)))
    except RuntimeError as exc:
        print(f"attempt {attempt}: crashed, {exc}")
print("real sends:", outbox.read_text().count("sent INV-1001"))
```

Run with a fresh folder (`mkdir run && python3 journal.py run`), it printed:

```text
attempt 1: crashed, process died before the result was saved
attempt 2: outbox says done, saved sent:INV-1001
real sends: 1
```

The same job with no journal, where the restart simply runs the step again, printed `real sends: 2`. In real life that is a customer who gets two invoices while your log shows one agent run that looks fine. The journal costs two small writes per step. If the outside system cannot be asked ("did this already happen?"), do not let a restarted agent guess: stop and put a human on it.

**Your keys do not get longer.** For a remote MCP server that needs a login, the guide says to send a current access token on every new request, and that a reasoning deadline does not extend the token's lifetime. So a run that outlives its token stops for a reason the model had nothing to do with. It is the same lesson as [Your Overnight Agent Job Has a Login With an End Date](/blog/agent-job-login-has-an-end-date/), with a longer clock.

**A longer run is not a looser sandbox.** OpenAI's Codex docs say that starting a goal does not grant broader access: the same sandbox and approval policy apply, and the run pauses when it needs a decision. [Source: https://learn.chatgpt.com/docs/long-running-work] I read that as the vendor agreeing with the first half of this page. Hours of unattended work are exactly when `cd`, nested helpers, and stale grants matter most.

Two more lines from the docs belong on the ticket, because they are about the bill. The guide says persistent reasoning can increase token usage and cost, and suggests comparing output quality and tokens against a plain effort setting before you use it at scale. The Codex page says Persistent mode can use substantially more tokens on some tasks, so you may reach usage limits sooner, and that while the app shows **Resting** between checks it uses no model tokens. So the budget rule from earlier still holds: the parent's meter is the one you read, and a day-long run needs a ceiling written down before the first turn, not after the first invoice.

| Ticket line | Why it is there | What I check |
| --- | --- | --- |
| Cutoff time, in UTC | The clock counts queue and tool waits | Slowest tool call this week, in seconds |
| Journal before side effects | A restart must not redo finished work | Run the toy above against your real step |
| Token lifetime vs run length | Deadline does not extend a login | Shortest-lived credential the run touches |
| Ceiling in tokens | Longer runs can cost more | Parent budget including helpers |
| Named owner of the revert | A green run is not a reviewed one | A person, written on the ticket |

{{< field-note title="Field note" >}}
On the Laravel SaaS projects I maintain, the job that worries me is not the clever one. It is the queue worker that sends a mail or writes a payment row, and then a deploy kills it before the job is marked done. Queue workers taught the journal rule long before agents did: before the step touches something real, write down what it is about to do and under which id, and on restart ask the real system first. A 24-hour agent run is a queue worker that can talk. Treat it like one.
{{< /field-note >}}

## Two silent stops that are not the sandbox

A long-running job can also stop for reasons that have nothing to do with a directory change. Two came up in the first week of November. A stored sign-in has an end date, and Claude Code's `claude auth status` now reports it as `loginExpiresAt`. And a `claude -p` run used to exit 0 in several cases where it had not saved or done the work, such as a full disk that lost the transcript. Both fixes are small, and both are the same lesson as the sandbox: a job that looks alive is not a job that is still allowed to work, or still finishing it.

{{< field-note title="Field note" >}}
On the Laravel SaaS projects I maintain, the check that survives staff changes is a file, not a dashboard: the job names the artifact it must leave behind, and the wrapper fails when that file is missing or older than the start of the run. I wrote the login-date version of that check, with a preflight script and a three-proof wrapper, in [Your Overnight Agent Job Has a Login With an End Date](/blog/agent-job-login-has-an-end-date/).
{{< /field-note >}}

## When a long run feels slow, is it the wait or the bill?

The common complaint about a long agent run is not that it failed. It is that it got slower the longer it ran. The turn at hour three takes much longer to start than the turn at minute five, and someone says the model got worse. Before you change a model, a prompt, or a plan, find out which of two different problems you have. They look the same in a chat window and need different fixes.

This is why long-running AI agents slow down in production. Every turn of an agent loop sends the whole conversation again: your instructions, every tool result, every earlier answer. At hundreds of thousands of tokens, re-uploading and re-reading all of that adds seconds before the first word comes back.

On 2026-11-02 Anthropic announced **message threads** for its Messages API (public beta). You send the full conversation once, and on each later turn you send only the new messages plus the `id` of the previous response. Anthropic says that with threads on by default for most Claude Code users, requests with 500k to 1M tokens see median time to first token drop by **about 35%**. [Source: https://claude.com/resources/articles/message-threads] The News Stack reported the same figure and the headline caveat: the token bill stays the same. [Source: https://thenewstack.io/anthropic-claude-message-threads/]

Read that 35% as the vendor's number for the vendor's own traffic. I have not measured it on my repos, and you should not assume it for yours.

The caveat is the part a junior developer can use today. Anthropic's article says Claude still reads the full conversation on every turn, so token usage stays the same, and the docs say threads do not change pricing or rate limits. [Source: https://platform.claude.com/docs/en/build-with-claude/message-threads] A thread fixes a *wait* problem (a big request to upload). It does nothing for a *bill* problem (a big conversation to read).

| Symptom | Likely problem | First thing to check |
| --- | --- | --- |
| First word arrives late, tokens per turn look normal | Wait | Is the whole conversation re-sent each turn? |
| First word is fine, tokens billed per turn keep climbing | Bill | What is the agent re-reading that it no longer needs? |
| One slow turn after a pause, then fast again | Neither | Did a thread expire during the pause? |

That last row is a documented rule, not a guess. A thread expires 5 minutes after its last request, the API deletes it no more than 1 hour after last use, and a continue request on a dead thread returns a 404 (`thread_not_found`) until you send the full conversation again. [Source: https://platform.claude.com/docs/en/build-with-claude/message-threads] So a run that waits on a human review for ten minutes will have one slow turn when it resumes. That is the design, not a regression.

You do not need threads to answer the question. You need two numbers per turn: seconds to first token, and input tokens billed. Log them for one long run. If the first word is slow while billed input per turn stays flat, you have a wait problem. If the first word is fine while billed input keeps climbing, you have a bill problem, and a thread will not shrink it. The cut-offs are yours to pick from your own runs; I do not have a vendor number for them. Both are numbers a dashboard hides until you log them per turn, like the nested-helper budget earlier on this page.

Three rules I would write on the ticket before turning threads on:

1. **Your app keeps its own copy of the conversation.** The docs say so directly: no response tells you whether the API stored that turn, and you find out on the next continue. Build the replay path first.
2. **Message threads are not eligible for zero data retention.** The API holds a thread in memory for up to an hour. If your contract or customer promises zero retention, a named person decides this, not the agent harness.
3. **Threads do not mix with everything.** The docs list Message Batches, token counting, and compaction on demand as unsupported, and organizations with HIPAA readiness or inference hooks are excluded. If your agent leans on any of those, check before you assume the speed-up applies.

{{< field-note title="Field note" >}}
On the Laravel SaaS projects I maintain, "the model got worse tonight" is a claim I no longer accept without a log. The check I ask for is one line per turn: how long until the first word, and how many input tokens were billed. It costs nothing to add, and it turns a vendor announcement into a lookup instead of an argument. It is the same habit as [Node patch day: where your version lives](/blog/node-patch-day-where-your-version-lives/): write the fact down where the next person can find it before you need it.
{{< /field-note >}}

The same rule applies to platform announcements generally: copy the date and the number together with its source, and only then change your setup. I wrote the pipeline version of that for a different vendor in [A Red Fork PR on Nov 9 or 16 May Be a GitHub Rehearsal, Not Your Bug](/blog/red-fork-pr-github-rehearsal-pull-request-target/).

## What you should do Monday morning

1. Write the sandbox root on the ticket. One path. One named human.
2. Add `scripts/assert-sandbox-after-cd.sh` and run it after every agent `cd`. Fail the job if cwd leaves the root.
3. Count nested helper tokens on the parent budget. If you cannot see helper spend, you do not have a budget.
4. Store raw tool payloads and the bytes the model saw. If they differ, a human says why.
5. Stop the run when any of those artifacts is missing. Chat text is not an artifact.
6. Log two numbers per turn (seconds to first token, input tokens billed) for one long run. Decide wait, bill, or neither from the log before you change a model or a plan.
7. If a run may last hours, write its cutoff time in UTC on the ticket and find your slowest tool call. A tool result that arrives after the cutoff is rejected.
8. Pick one agent step that changes something outside your code (mail, payment, deploy). Add the journal from the toy above, and kill the process halfway to see what the restart does.
9. Write down the shortest-lived credential the run touches. If it expires before the run ends, fix that before the run starts.

## Further reading

- {{< source href="https://developers.openai.com/api/docs/guides/persistent-reasoning" label="OpenAI — Persistent reasoning guide (beta): deadline, clock tool, steering, crash recovery" >}}
- {{< source href="https://learn.chatgpt.com/docs/long-running-work" label="ChatGPT Learn — Long-running work: Persistent mode, Goal mode, sandbox and approvals" >}}
- {{< source href="https://claude.com/resources/articles/message-threads" label="Anthropic — Make long-running agents faster with message threads (2026-11-02)" >}}
- {{< source href="https://platform.claude.com/docs/en/build-with-claude/message-threads" label="Claude Platform docs — Message threads (expiry, errors, data retention)" >}}
- {{< source href="https://thenewstack.io/anthropic-claude-message-threads/" label="The New Stack — message threads speed up Claude Code, token bill stays the same" >}}
- {{< source href="https://github.com/openai/codex/releases/tag/rust-v0.151.0" label="Codex CLI notes: sandbox after /cd, nested tokens, MCP rewrite" >}}
- {{< source href="https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents" label="Anthropic — Effective harnesses for long-running agents" >}}
- {{< source href="https://www.faros.ai/blog/ai-acceleration-whiplash-takeaways" label="Faros — AI acceleration whiplash takeaways" >}}
- [Your AI Agent Pipeline Has No Zombie Detection](/blog/your-ai-agent-pipeline-has-no-zombie-detection-heres-how-to-add-it/)
- [claude -p Exit Code 0 but Nothing Happened: How to Catch It](/blog/claude-p-exit-0-skipped-step/)
- [Git Trailers: What They Are and How to Use Them in a Team](/blog/git-trailers-handoff-contract/)
- [An Auto-Started Codex Background Server Is Not Compatible Settings](/blog/auto-start-is-not-compatible-settings/)
- [A green cron exit is not a finished job](/blog/a-green-cron-exit-is-not-a-finished-job/)
