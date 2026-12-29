---
title: "claude -p Exit Code 0 but Nothing Happened: How to Catch It"
date: 2026-12-16T07:00:00+07:00
draft: false
slug: "claude-p-exit-0-skipped-step"
description: "A claude -p job can exit 0 even when Claude Code refused a command. See how to read permission_denials and a guard script for cron and CI."
answer: "`claude -p` can exit with code 0 even when Claude Code refused to run a command, because a refused command does not count as a failed run. Use `--output-format json` and check the `permission_denials` list. If it is not empty, fail the job. Also check that the file the job should create really exists."
topics: ["ai-agents"]
tags: ["claude-code", "claude-p", "headless", "permissions", "unattended-jobs", "exit-codes", "xargs", "agent-ops"]
cover: /covers/claude-p-exit-0-skipped-step.png
seo:
  primaryQuery: "claude -p exit code 0 permission_denials"
  secondaryQueries:
    - "claude code xargs allow rule needs approval"
    - "claude -p ignoring permissions.allow workspace not trusted"
    - "claude code headless job skipped command exit 0"
---

Picture a small nightly job. Every evening a script runs `claude -p`, Claude Code's non-interactive mode, and asks it to delete temp files older than a week. The job has run for months. The CI check is green every morning.

Then you open the storage folder and the temp files are still there.

Nothing crashed. Nobody was signed out. The script printed "tidy finished" and exited 0. Claude Code was asked to run a command, said "that needs approval," and nobody was awake to approve it.

Two Claude Code releases in the last two days changed how this kind of command is judged, so I installed three builds side by side and ran the same command through each. This post is what I saw, a 50-line guard script you can copy, and one decision per job.

<!--more-->

The question is not whether the job works on the night you write it; it is whether you can tell, the next morning, that it did the thing and did not merely finish.

## What the two releases say

I read the full notes of both releases this morning.

**v2.1.347** was published on Dec 14 at 19:55 UTC. At least four lines in the main list are marked "Changed (breaking)", and two of them matter for unattended jobs. In the notes' own words:

- "Bash allow rules such as `Bash(rm *)` and `Bash(sed *)` to no longer cover those commands when `xargs` runs them: they now ask, or are refused in `claude -p`"
- "Agent SDK apps and Claude Code GitHub Actions: read-only Bash commands with shell syntax, such as `$` or brackets, now need the app's permission or a `Bash` allow rule"

**v2.1.348** followed on Dec 15 at 20:07 UTC. Two lines touch the same ground:

- "Improved `claude -p` and `dontAsk` mode: when a permission rule allows a program but not through `xargs`, Claude now runs the program directly instead of giving up."
- "Changed VS Code and `claude -p` to stop before a Claude plan's chat continues on a Console API key. To go on, use `/fork` in VS Code, or `--fork-session` or `--allow-account-switch` with `claude -p`"

Two plain-words translations before we go on.

An **allow rule** is a line in your Claude Code settings that says "this kind of command is fine, do not ask me." `Bash(rm *)` means "any command that starts with `rm`." In an interactive session, a command with no matching rule makes Claude Code stop and ask you. In `claude -p` there is nobody to ask, so the command is refused.

**`xargs`** takes a list of names from the left side of a pipe and runs another command on them: `find . -name '*.tmp' | xargs rm`. Before 2.1.347, a rule for `rm` was enough for that line. After it, the `xargs rm` part counts as its own thing that needs its own approval.

The same notes have two more breaking lines, about `CLAUDE_CONFIG_DIR` and TLS certificates. I did not test them, so they stay out of the claims below.

## How I tested it

I wanted the real Claude Code permission code to make the decision, without paying for a model run or touching a real project. So:

1. I installed `@anthropic-ai/claude-code` at exactly 2.1.346 (the build before the change), 2.1.347 and 2.1.348, each in its own throwaway folder under `/opt/data/tmp/`. npm did not run the packages' install script on this host, so I ran each package's own `install.cjs` by hand to fetch the native binary.
2. I wrote a tiny stand-in for the model API. It is **not** a model. It answers the first request with one canned Bash tool call, and answers the next request with the word "done."
3. I pointed the CLI at it with `ANTHROPIC_BASE_URL` and a dummy key, in a throwaway folder with its own `HOME` and its own `.claude/settings.json`.

The part of the stand-in that matters is how it emits the tool call. Everything else is plumbing:

```python
def sse(event, data):
    return f"event: {event}\ndata: {json.dumps(data)}\n\n".encode()

# Inside the request handler: answer with one Bash tool call.
w(sse("content_block_start", {"type": "content_block_start", "index": 0,
      "content_block": {"type": "tool_use", "id": "toolu_01",
                        "name": "Bash", "input": {}}}))
w(sse("content_block_delta", {"type": "content_block_delta", "index": 0,
      "delta": {"type": "input_json_delta",
                "partial_json": json.dumps({"command": command,
                                            "description": "make a file"})}}))
w(sse("content_block_stop", {"type": "content_block_stop", "index": 0}))
```

The runner then calls `claude -p "make one file" --output-format json` in the project folder and prints the exit code, the files that exist afterwards, the `permission_denials` field from the JSON, and what the CLI told the stand-in about the tool call.

The project settings were two allow rules, `Bash(printf *)` and `Bash(touch *)`. I used `touch` instead of the release notes' `rm` and `sed` so a bad run could not delete anything. The command the stand-in asked for was:

```bash
printf 'made-by-xargs.txt\n' | xargs touch
```

![Three builds, one command: the same allow rules and the same xargs line, run through 2.1.346, 2.1.347 and 2.1.348, with exit code, file created and refusals counted for each](/img/claude-p-exit-0-skipped-step-1.png)

### What a stand-in can and cannot tell you

It can tell you what the CLI itself decides about a tool call: allow, refuse, and what it says back. It cannot tell you what a real model does with that answer, so every "the model retried" in this post is the stand-in following a script I wrote. The stand-in also says "done" no matter what happened. A real model can write something more honest in its final text. Your script should not depend on that.

All runs are Linux x64, Node 26.

## What happened

Same rules, same command, three builds. I also ran a control with a plain `touch made-direct.txt`.

| Build | Exit code | `is_error` | `xargs touch` ran | `permission_denials` | `touch` directly |
|---|---|---|---|---|---|
| 2.1.346 | 0 | false | yes, file created | 0 entries | file created |
| 2.1.347 | 0 | false | **no, file missing** | 1 entry | file created |
| 2.1.348 | 0 | false | **no, file missing** | 1 entry | file created |

Read the second and third columns again. On 2.1.347 and 2.1.348 the process exits 0, the JSON says `subtype: success` and `is_error: false`, and the file was never made. The only place the truth shows up is the `permission_denials` list in that same JSON.

This is the part the docs already hint at. The headless page says Claude Code "exits with code 0 on success and a non-zero code when the run fails." A refused command is not a failed run in that sense. In my runs the process finished, one tool call was denied, and the JSON still said success. Plan for that: exit code 0 cannot be your proof that a step happened.

### What the CLI says back, and what changed in the second release

Here is the text the CLI sent to the model after it refused the `xargs` line.

On 2.1.347:

```text
This Bash command contains multiple operations. The following part requires approval: xargs touch
```

On 2.1.348, the same, plus one more paragraph:

```text
This Bash command contains multiple operations. The following part requires approval: xargs touch

Permission rules already allow touch, but not through xargs. Run touch itself instead, with each file's path written out (no wildcards, braces or $(...)).
```

![What the CLI tells the model after refusing xargs touch: one sentence in 2.1.347, the same sentence plus a hint to run touch itself in 2.1.348](/img/claude-p-exit-0-skipped-step-2.png)

That second paragraph is what the 2.1.348 note describes as Claude running "the program directly instead of giving up." In my run the CLI did not run `touch` itself. It handed the model a hint, and the model had to act on it.

To see what happens when the model acts on the hint, I made the stand-in follow it: after an error containing the word "itself," it sends a second tool call, `touch made-by-xargs.txt`. On 2.1.348 the file was then created. `permission_denials` still listed the first, refused attempt.

Two consequences:

- A job that used to depend on a one-line pipeline can now recover on 2.1.348, if the model takes the hint. Whether it does is up to the model, not your settings.
- A denial in the list does not mean the step failed. It means something was refused on the way. You decide whether that is a warning or a failure.

## A second silent skip with an older cause

While I was setting this up, my first run, on 2.1.347, printed this on stderr and still exited 0:

```text
Ignoring 2 permissions.allow entries from .claude/settings.json: this workspace has not been trusted. Run Claude Code interactively here once and accept the trust dialog, or set projects["<path>"].hasTrustDialogAccepted: true in <home>/.claude.json.
```

I had not marked the throwaway folder as trusted, so the CLI dropped the project's allow rules. I re-ran this case on all three builds with a plain `touch made-direct.txt` and `Bash(touch *)` allowed. All three behaved the same: the warning on stderr, exit code 0, no file, one entry in `permission_denials`. So this is **not** new in 2.1.347. It is the same silent shape from a different cause, and it matters to any CI runner that checks out a fresh folder every night.

{{< note type="warning" title="Allow rules in the repo are not the same as allow rules in effect" >}}
On a fresh CI checkout nobody has ever clicked the trust dialog. In my test the project's `.claude/settings.json` allow rules were ignored with one line on stderr. The same docs page says `claude -p` still runs the hooks in `.claude/settings.json` in a folder you have never trusted. Rules that allow things were dropped; hooks that run things were not. Test what your CI runner really loads.
{{< /note >}}

## The guard: fail loudly when something was refused

The fix is not clever. After `claude -p` returns, read the JSON it printed and compare it with what you expected. Fail if anything was refused, if the CLI said it ignored your allow rules, or if the file the job was supposed to produce is missing.

Here is the whole script. It uses the Python standard library only.

```python
#!/usr/bin/env python3
"""claude_job_guard.py - run `claude -p` and fail loudly when a step was skipped.

usage: claude_job_guard.py "<prompt>" [more claude flags]
env:   CLAUDE_BIN      claude executable (default: claude)
       GUARD_EXPECT    comma-separated files that must exist after the run
exit:  0 ok | 3 output was not JSON | 4 something was skipped or missing
"""
import json
import os
import subprocess
import sys
from pathlib import Path


def main() -> int:
    claude = os.environ.get("CLAUDE_BIN", "claude")
    cmd = [claude, "-p", *sys.argv[1:], "--output-format", "json"]
    cp = subprocess.run(cmd, capture_output=True, text=True)
    if cp.returncode != 0:
        print(f"GUARD FAIL: claude exited {cp.returncode}\n{cp.stderr.strip()}")
        return cp.returncode

    try:
        data = json.loads(cp.stdout)
    except json.JSONDecodeError:
        print("GUARD FAIL: stdout was not JSON")
        return 3

    problems = []
    if data.get("is_error"):
        problems.append(f"result is_error=true ({data.get('subtype')})")
    for d in data.get("permission_denials") or []:
        tool_input = d.get("tool_input", {})
        problems.append(f"refused {d.get('tool_name')}: {tool_input.get('command', tool_input)}")
    for line in cp.stderr.splitlines():
        if line.startswith("Ignoring") and "permissions.allow" in line:
            problems.append(line[:120])
    for name in filter(None, os.environ.get("GUARD_EXPECT", "").split(",")):
        if not Path(name).exists():
            problems.append(f"expected file missing: {name}")

    if problems:
        print("GUARD FAIL: exit code was 0, but")
        for p in problems:
            print(f"  - {p}")
        return 4
    print("GUARD OK: no refusals, expected files present")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

I ran it through the same three builds. This is the output, copied from the run:

```text
== guard on claude 346 | case=gx | guard exit 0
GUARD OK: no refusals, expected files present
== guard on claude 347 | case=gx | guard exit 4
GUARD FAIL: exit code was 0, but
  - refused Bash: printf 'made-by-xargs.txt\n' | xargs touch
  - expected file missing: made-by-xargs.txt
== guard on claude 348 | case=gx | guard exit 4
GUARD FAIL: exit code was 0, but
  - refused Bash: printf 'made-by-xargs.txt\n' | xargs touch
  - expected file missing: made-by-xargs.txt
```

For the untrusted-folder case on 2.1.348 (header line `== guard on claude 348 | case=gun | guard exit 4`) it printed:

```text
GUARD FAIL: exit code was 0, but
  - refused Bash: touch made-direct.txt
  - Ignoring 1 permissions.allow entry from .claude/settings.json: this workspace has not been trusted. Run Claude Code inte
  - expected file missing: made-direct.txt
```

Two limits of this guard, so you do not over-trust it:

- It treats **any** refusal as a failure. In the follow-the-hint run above, the file was created and the job did its work, but the earlier refusal would still fail the guard. If you would rather get a warning, change `problems.append` for denials into a `print` and keep `GUARD_EXPECT` as the hard check.
- `GUARD_EXPECT` only works if you can name the file your job is supposed to make. Jobs with no artifact need a different proof. I wrote about that pattern in [Empty Tool Output Is Not Success Until the Harness Says Interrupted](/blog/empty-tool-output-is-not-success/).

![The guard in order: run claude -p with JSON output, then check refusals, ignored allow rules and the expected file, and only then say OK](/img/claude-p-exit-0-skipped-step-3.png)

## Decide once per job: fail loudly, add the rule, or change the step

For each unattended job, pick one. I would pick in this order.

**1. Fail loudly (the default).** Wrap the call with the guard, and let the job turn red. You find out the same morning, with the exact refused command in the log.

**2. Add the exact rule.** If the job really should run `xargs touch`, say so in settings. I tested this on 2.1.347 and 2.1.348 with `Bash(printf *)` and `Bash(xargs touch *)` allowed, and the guard printed `GUARD OK` on both:

```json
{
  "permissions": {
    "allow": [
      "Bash(printf *)",
      "Bash(xargs touch *)"
    ]
  }
}
```

Keep the rule as narrow as the command. `Bash(xargs *)` would allow `xargs` to run anything on the list, which is a much bigger door than the one you wanted to open. That is the same lesson as in [One Matching Glob Is Not a Sandbox Exemption for the Rest of the Line](/blog/one-matching-glob-is-not-a-whole-line-exemption/): name the whole line, not just the first word.

**3. Change the step.** Write the prompt so Claude does not need `xargs`: "delete each file with `rm`, writing out every path." That is what the 2.1.348 hint asks for anyway.

The docs describe one more option I did **not** test: `--permission-prompts none`, which requires Claude Code v2.1.259 or later. They say that with it, "Anything that would prompt is denied unless a PermissionRequest hook allows it" and Claude "is told that nobody can approve the request and not to retry it." It is the explicit way to say "nobody is here" instead of finding out by accident, and the docs say the refusals then show up in `permission_denials`, the same list the guard reads. I would still keep the guard.

## Find your own jobs in five minutes

You do not need a tool for this. Three searches in your repo list the jobs that matter. I built a throwaway repo shaped like a normal team's nightly job (a settings file with `Bash(rm *)` and `Bash(sed *)`, a shell script that calls `claude -p`, a prompt that mentions `xargs rm`, and a workflow with an API key) and ran the searches:

```bash
echo '--- 1. who runs claude headless'
grep -rn -E 'claude (-p|--print)' scripts .github || true
echo '--- 2. which Bash allow rules exist'
grep -n 'Bash(' .claude/settings*.json || true
echo '--- 3. what else the notes touched'
grep -rn -E 'xargs|CLAUDE_CONFIG_DIR|credentials\.json|ANTHROPIC_API_KEY' prompts scripts .github .claude || true
```

Output from the throwaway repo:

```text
--- 1. who runs claude headless
scripts/nightly-tidy.sh:2:claude -p "$(cat prompts/tidy.md)" --output-format json > tidy.json
--- 2. which Bash allow rules exist
3:    "allow": ["Bash(rm *)", "Bash(sed *)", "Bash(git status)", "Read"]
--- 3. what else the notes touched
prompts/tidy.md:1:Find *.tmp files older than 7 days under storage/ and delete them with find and xargs rm.
.github/workflows/nightly.yml:10:          ANTHROPIC_API_KEY: ${{ secrets.ANTHROPIC_API_KEY }}
```

Notice what the search shows that you cannot see in the script: the `xargs` is not in the shell script at all. It is in a prompt file, a sentence of English. The model chooses to use `xargs` because the prompt says so. If your jobs use prompts like that, searching shell files for `xargs` finds nothing.

To wire the guard into a workflow, replace the direct call with the wrapper and name the file the job must make:

```yaml
      - name: Nightly tidy
        env:
          ANTHROPIC_API_KEY: ${{ secrets.ANTHROPIC_API_KEY }}
          GUARD_EXPECT: tidy-report.md
        run: python3 scripts/claude_job_guard.py "$(cat prompts/tidy.md)"
```

{{< field-note title="Field note" >}}
The shape here is old and every framework has it. A Laravel queue job that catches its own exception and returns normally shows up as processed; the dashboard is green and the work is not done. I treat `claude -p` the same way when I look at an agent job that touches a Laravel or Vue project. The question I ask is not "did it exit clean" but "which artifact would exist tomorrow morning only if the step ran." If I cannot name one, the job has no proof, and no amount of permission tuning fixes that. Claude Code does list the refusal in `permission_denials`. Your job still has to look at it.
{{< /field-note >}}

## What I did not verify

- **A real model.** My stand-in always answered with the same tool call and always said "done." A real model can pick another way to delete files, retry differently, or say honestly that it could not. The permission decision belongs to the CLI, and that is the part I tested.
- **The API-key billing stop in 2.1.348.** The note says `claude -p` now stops before a Claude plan's chat continues on a Console API key. My runs used an API key from the start, so I never hit that line. If your job signs in with a plan and then falls back to a key, read the note and test it on a spare run.
- **`CLAUDE_CONFIG_DIR`, the TLS change, the container sign-out line.** In the notes, not tested here.
- **GitHub Actions, Windows, macOS.** Linux x64 only.
- **Your allow rules.** I used `touch` on purpose. The release names `rm` and `sed`. The notes say those also stop matching under `xargs`, but I did not run them.

## What you should do Monday morning

1. Run the three searches above in each repo that has a scheduled Claude Code job. Write down the list of jobs, even if it has one entry.
2. For each job, name the file or output that would exist only if the step ran. If you cannot name one, add a line to the prompt that makes the job write a short report file.
3. Put `claude_job_guard.py` between the scheduler and `claude -p`, with `GUARD_EXPECT` set to that file. Run it once by hand and read the output.
4. Check which Claude Code version each runner actually uses (`claude --version` in the job log). A runner on 2.1.347 and a laptop on 2.1.348 will not behave the same.
5. For every refusal the guard shows, choose: add the narrow rule, change the prompt, or leave the job red on purpose. Write the choice next to the job in your runbook so the next person does not re-decide it at 2 a.m.
6. Open a fresh checkout of the repo on the runner and look for the `Ignoring ... permissions.allow` line on stderr. If it is there, your project rules are not in effect.

If you keep notes on how your team runs agents, the related posts are collected on [AI Agent Operations](/ai-agent-operations/) and [Developer Tools](/developer-tools/). The habit of checking a login before an overnight run is in [Your Overnight Agent Job Has a Login With an End Date](/blog/agent-job-login-has-an-end-date/), and what a "waiting" run looks like from the outside is in [Waiting for Your Input Is Not a Finished Background Agent](/blog/waiting-for-input-is-not-finished/). New here? [Start Here](/start-here/) lists the posts in reading order.

## Further reading

- {{< source href="https://github.com/anthropics/claude-code/releases/tag/v2.1.347" label="Claude Code v2.1.347 release notes (Dec 14)" >}}
- {{< source href="https://github.com/anthropics/claude-code/releases/tag/v2.1.348" label="Claude Code v2.1.348 release notes (Dec 15)" >}}
- {{< source href="https://code.claude.com/docs/en/headless" label="Claude Code docs: run Claude Code programmatically (exit codes, permission prompts)" >}}
