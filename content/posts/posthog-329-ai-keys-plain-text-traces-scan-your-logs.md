---
title: "An Attacker Took 329 AI Keys From PostHog. They Were Sitting in Plain-Text Prompts and Traces. Scan Your Own Logs Today"
date: 2026-12-12T07:00:00+07:00
draft: false
slug: "posthog-329-ai-keys-plain-text-traces-scan-your-logs"
description: "PostHog says an attacker took 329 AI provider keys that were sent to it in plain text. What PostHog says happened, how the same thing builds up in your own logs, and a ten-minute scan, redact and rotate check I ran."
topics: ["tutorials"]
tags: ["posthog", "api-keys", "secrets", "llm-traces", "logging", "redaction", "laravel", "ai-agents"]
cover: /covers/posthog-329-ai-keys-plain-text-traces-scan-your-logs.png
seo:
  primaryQuery: "posthog attack ai provider keys plain text traces"
  secondaryQueries:
    - "how to find api keys in logs"
    - "redact api keys from llm traces"
    - "laravel failed_jobs payload api key"
---

On Dec 11, PostHog published an account of an attack on its own systems. One line in the summary matters to anyone who builds with AI: the attacker "took 329 third-party AI provider keys," and those keys "were sent in plain text to PostHog, such as LLM traces, AI chats, and SQL queries."

You do not have to use PostHog for this to be your problem. Any app that records what people type into an AI feature can end up holding other people's keys, because people paste keys into chat boxes. Then the key sits in a log, a trace, a queue table or a query history, and whoever gets into that system gets the key too. I read PostHog's post this morning, wrote a small scanner, ran it on fake keys and on my own AI agent's history, and the second result taught me something I did not expect. The question is not whether your logging works. It is whether what it recorded is something you can afford to lose.

<!--more-->

## What PostHog says happened

This is PostHog's own account. I have not verified it beyond reading it, and I did not test anything against PostHog.

Between Dec 6 and Dec 8, an attacker chained several bugs to get into PostHog's internal systems. "Chained" means each bug opened the door to the next one. PostHog's timeline, all in UTC:

- **Dec 6, 19:35:** the first successful request. The attacker used a bug in PostHog's MCP server to send requests to internal services.
- **Dec 7:** through the same route, the attacker reached an old internal endpoint with a SQL injection bug, ran 32 queries against the US database, and got elevated account access.
- **Dec 7 to 8:** the attacker connected to a data warehouse server and searched 14 days of query logs and internal AI traces for secrets.
- **Dec 8, 05:56:** the last successful signed-in request, which PostHog describes as a probe to see if credentials still worked.

PostHog says the attacker was after secrets: "mostly they seem to have wanted AI inference keys for providers like OpenAI, Anthropic, and Google," because a stolen key lets someone run models on the owner's account without paying the bill. It says it was alerted by an AI-driven log investigation tool, fixed every bug it knows the attacker used, worked with each provider to revoke the exposed keys, and paused all feature work while engineers harden the systems. It also says it has no evidence the attacker downloaded any customer's analytics events or session recordings, and that fewer than 0.5% of organizations were affected.

The number to hold on to is 329. Here is how it breaks down by provider, from PostHog's table.

![Horizontal bar chart of the 329 AI provider keys taken, by provider: Google 250, OpenAI 26, Anthropic 25, Groq 13, OpenRouter 12, xAI 3.](/img/posthog-329-ai-keys-plain-text-traces-scan-your-logs-1.png)

Google is about three in four. PostHog's post does not say which Google product those keys were for, so I will not guess.

PostHog also emailed three groups of people. This table shows who got a message and why, because the "why" tells you what you would have to do in their position.

| Who PostHog emailed | How many | What they were asked to do |
| --- | --- | --- |
| People whose projects sent an exposed key to PostHog | 760 | Each email lists the provider and the last 4 characters of each key |
| Owners and admins who had saved keys in AI Observability settings | 2,365 | PostHog says it cannot revoke these keys, so each customer must replace them |
| Customers whose names and emails the attacker viewed | 321 | PostHog says no secrets or keys were in that data |

## The part that applies to you: three doors into the same log

PostHog lists three places the 329 keys came from. Read them as three ways a key gets into any log, not just theirs.

1. **Customers pasted keys into a setup wizard or a SQL query.** Someone is in a hurry, the form has a "paste your key" box, and the text gets stored with everything else.
2. **Their users' keys were in the LLM traces that customer products sent.** A product built on PostHog sent its prompts and responses as traces. If one of that product's own users typed a key into the chat, the key went along.
3. **PostHog's own AI features copied them.** When those features summarize or group a customer's traces, they record that work in PostHog's internal project. In PostHog's words: "If a trace contained a key, our copy contained it too."

Picture a support chatbot on your site. A user writes, "It says my key is invalid, here it is, can you check?" The chatbot answers. Your app logs the prompt, because you wanted logs. A queue job summarizes the chat for a dashboard. If the job fails, a copy of its input goes into a failure table. Now one key lives in a log file, a trace tool, a summary and a failure record. That is a made-up scenario, and it is the same shape as door number two.

![Flow diagram: three doors feed one box, stored as plain text in logs, traces and query history, which the attacker searched for 14 days.](/img/posthog-329-ai-keys-plain-text-traces-scan-your-logs-2.png)

PostHog's advice for everyone is blunt: never put a secret in a prompt, an event or a trace, and if you did, replace that secret in the service it belongs to. It adds that "a key that you don't recognize can belong to one of your users," which is the door-two case.

## Check 1: find key-shaped text in your own files

The fastest first look is `grep`. This lists only the names of files that contain something key-shaped, so it never prints a key. I ran it on a fixture folder (more on that below) and it listed three files.

```bash
grep -rEIl 'sk-ant-[A-Za-z0-9_-]{20,}|sk-or-v1-[A-Za-z0-9]{20,}|sk-(proj|svcacct|admin)-[A-Za-z0-9_-]{20,}|AIza[0-9A-Za-z_-]{35}|gsk_[A-Za-z0-9]{20,}|xai-[A-Za-z0-9]{20,}' your-log-folder
```

Where do these shapes come from? I took the Anthropic (`sk-ant-api03-` plus a long tail), Google (`AIza` plus 35 characters) and OpenAI (`sk-proj-`, `sk-svcacct-`, `sk-admin-`) shapes from the rules in gitleaks, an open-source secret scanner, version 8.30.1. For the others I used the providers' own pages: OpenRouter's authentication docs say an API key is `sk-or-v1-` followed by 64 lowercase hexadecimal characters, Groq's docs show keys as `gsk_...`, and xAI's docs show console keys as `xai-` plus a masked tail. These are prefixes, not guarantees. Providers change formats, and your provider can use one I did not list, so read their docs before you trust a green result.

A list of file names is a start. I wanted a count, a provider guess, and a way to see whether the same key shows up many times without ever printing a whole key. So I wrote `keyscan.py`, Python standard library only. It prints the file and line, a provider guess, the length and the last 4 characters, which is the same amount of detail PostHog's own emails give. It exits with code 1 when it finds anything, so you can run it in a scheduled job and get an alert.

```python
#!/usr/bin/env python3
"""keyscan.py - find AI-provider-key-shaped strings in files, print them masked.

Usage:
    python3 keyscan.py PATH [PATH ...]      # files or folders
    python3 keyscan.py - < export.jsonl      # read stdin

It never prints a whole key: only the provider guess, the length and the last 4
characters. Exit code 1 if anything key-shaped was found (handy for CI).
"""
import hashlib
import os
import re
import sys

# Order matters: specific prefixes first, the loose OpenAI "sk-" shape last.
START = r"(?<![A-Za-z0-9_\-])"
PATTERNS = [
    ("anthropic",  re.compile(START + r"sk-ant-[A-Za-z0-9_\-]{20,}")),
    ("openrouter", re.compile(START + r"sk-or-v1-[A-Za-z0-9]{20,}")),
    ("openai",     re.compile(START + r"sk-(?!ant-|or-)(?:proj-|svcacct-|admin-)?[A-Za-z0-9_\-]{20,}")),
    ("google",     re.compile(START + r"AIza[0-9A-Za-z_\-]{35}")),
    ("groq",       re.compile(START + r"gsk_[A-Za-z0-9]{20,}")),
    ("xai",        re.compile(START + r"xai-[A-Za-z0-9]{20,}")),
]
TEXT_SUFFIXES = {".log", ".txt", ".json", ".jsonl", ".ndjson", ".csv", ".sql", ".md", ".env", ".yml", ".yaml"}
MAX_BYTES = 50 * 1024 * 1024


def find_keys(text):
    """Yield (provider, key) for every key-shaped string, each span counted once."""
    taken = []
    for provider, rx in PATTERNS:
        for m in rx.finditer(text):
            if any(m.start() < e and s < m.end() for s, e in taken):
                continue
            taken.append((m.start(), m.end()))
            yield provider, m.group(0)


def redact(text):
    """Replace every key-shaped string with [REDACTED:provider]."""
    spans = []
    for provider, rx in PATTERNS:
        for m in rx.finditer(text):
            if not any(m.start() < e and s < m.end() for s, e, _ in spans):
                spans.append((m.start(), m.end(), provider))
    for s, e, provider in sorted(spans, reverse=True):
        text = text[:s] + f"[REDACTED:{provider}]" + text[e:]
    return text


def iter_files(paths):
    for p in paths:
        if os.path.isdir(p):
            for root, _dirs, names in os.walk(p):
                for n in names:
                    f = os.path.join(root, n)
                    if os.path.splitext(n)[1].lower() in TEXT_SUFFIXES and os.path.getsize(f) <= MAX_BYTES:
                        yield f
        else:
            yield p


def scan_stream(name, fh, hits):
    for lineno, line in enumerate(fh, 1):
        for provider, key in find_keys(line):
            digest = hashlib.sha256(key.encode()).hexdigest()[:12]
            hits.append((name, lineno, provider, len(key), key[-4:], digest))


def main(argv):
    hits = []
    if argv == ["-"]:
        scan_stream("<stdin>", sys.stdin, hits)
    else:
        for f in iter_files(argv):
            try:
                with open(f, encoding="utf-8", errors="replace") as fh:
                    scan_stream(f, fh, hits)
            except OSError as e:
                print(f"skip {f}: {e}", file=sys.stderr)
    for name, lineno, provider, length, last4, _ in hits:
        print(f"{name}:{lineno}  {provider:<10} len={length:<3} ...{last4}")
    distinct = {h[5] for h in hits}
    by_provider = {}
    for h in hits:
        by_provider[h[2]] = by_provider.get(h[2], 0) + 1
    print(f"\n{len(hits)} hit(s), {len(distinct)} distinct key(s)  {by_provider or ''}")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]) if len(sys.argv) > 1 else print(__doc__) or 2)
```

To test it without touching a real key, I built a fixture folder with fake keys made of random characters at run time: one log line with a key in a user prompt, a trace file where the same key appears twice, a SQL file with three more, and a "clean" file full of strings that look similar but are not keys (a job name, a package name, a bare `sk-ant-`, a too-short `sk-short`). Here is what the scan printed.

```text
fixture/app.log:2  openai     len=56  ...AtYN
fixture/query.sql:1  google     len=39  ...3MBi
fixture/query.sql:2  openrouter len=73  ...23f9
fixture/query.sql:3  groq       len=56  ...fQJ7
fixture/query.sql:3  xai        len=64  ...yT9L
fixture/traces.jsonl:1  anthropic  len=73  ...wSPu
fixture/traces.jsonl:2  anthropic  len=73  ...wSPu

7 hit(s), 6 distinct key(s)  {'openai': 1, 'google': 1, 'openrouter': 1, 'groq': 1, 'xai': 1, 'anthropic': 2}
```

Seven hits, six distinct keys, and the same Anthropic-shaped key counted twice with the same ending. The clean file produced no hits. The exit code was 1.

## What I found in my own agent's history

Now the part I did not plan. I run an AI agent on a server that works on my behalf, and it keeps conversation history. I pointed the scanner at the agent's session and log folders first: 103 text files, about 18 MB.

```text
0 hit(s), 0 distinct key(s)
```

Zero. I could have stopped there and written "clean." But the agent's full conversation history does not live in those folders. It lives in one SQLite database file of about 1.3 GB, and my scanner skips it by file type because `.db` is not in the list of suffixes it reads. When you pass a file path directly, the scanner reads it whatever the suffix is. So I ran it on that file.

```text
11 hit(s), 4 distinct key(s)  {'openai': 5, 'anthropic': 6}
```

Eleven hits, four distinct. I did not want to print anything I did not have to, so I looked at the endings and lengths first. Three had endings `xxxx`, `FAKE` and `beef`, with lengths between 23 and 28 characters, which is what placeholders in documentation and test text look like. The fourth was 82 characters long, so I looked at a few characters around it. It was a news article URL slug that begins with `sk-` because the company in the headline is SK Hynix. My loose OpenAI pattern matches any `sk-` followed by 20 or more letters, digits, hyphens or underscores, and a long hyphenated slug fits.

So the result for my agent is: no real key found, one false positive, three placeholders. That is a good outcome, and it proves little. It is one agent, one day, and a scanner that only knows six shapes. The useful finding is the other one: my first scan said "clean" while the largest store of text was never read. If you scan your own system, find out where the text really lives before you trust a zero.

![Two result rows: session and log folders, 103 text files, 0 hits; one SQLite history file, about 1.3 GB, 11 hits and 4 distinct, all placeholders or a URL slug.](/img/posthog-329-ai-keys-plain-text-traces-scan-your-logs-4.png)

Here is a short list of places that tend to hold AI-feature text. Check each one for your own app.

| Place | Why it holds prompts | How to scan it |
| --- | --- | --- |
| Application log files | Many apps log the request and the model reply | `keyscan.py` on the folder |
| Queue failure tables | A failed job stores its input and the error | A `LIKE` query on the table (see the field note below) |
| Trace or observability tools | They store full prompts and responses on purpose | Export, then scan the export; check the tool's own redaction setting |
| Query history in an analytics or SQL tool | People paste keys into queries | Export the history, then scan |
| Chat exports and agent transcripts | They are the conversation | Pass the file path directly, including `.db` files |
| Backups of all of the above | A copy outlives the cleanup | Scan one recent backup |

## Check 2: stop new keys from entering the log

Finding old keys is cleanup. Redaction is prevention. The idea is simple: before a message reaches any log handler, replace anything key-shaped with a label. The key is gone before it can be written, shipped to a log service or copied by a summarizing job.

`keyscan.py` already has a `redact()` function. Here is a logging filter that uses it, followed by the tests I ran. In the test file, `keys` holds the six fake keys from the fixture.

```python
import io
import logging

from keyscan import redact, find_keys


class RedactKeys(logging.Filter):
    """Strip key-shaped strings before any handler sees the message."""

    def filter(self, record):
        record.msg = redact(record.getMessage())
        record.args = ()
        return True


buf = io.StringIO()
handler = logging.StreamHandler(buf)
handler.addFilter(RedactKeys())
log = logging.getLogger("chat")
log.setLevel(logging.INFO)
log.addHandler(handler)

# keys = the six fake keys from the fixture
log.info("user prompt: here is my key %s can you test it?", keys["openai"])
log.info("trace input: ANTHROPIC_API_KEY=%s", keys["anthropic"])
log.info("plain line, nothing to hide")

out = buf.getvalue()
print(out)

# No key-shaped string survives, and the sentence around it does.
assert list(find_keys(out)) == [], "a key survived redaction"
assert "here is my key [REDACTED:openai] can you test it?" in out
assert "ANTHROPIC_API_KEY=[REDACTED:anthropic]" in out
assert "plain line, nothing to hide" in out

# Redacting redacted text changes nothing.
assert redact(out) == out

# Every fake key from the fixture is caught.
for name, key in keys.items():
    assert redact(f"x {key} y") == f"x [REDACTED:{name}] y", name
print("redact tests: all passed")
```

This is what it printed:

```text
user prompt: here is my key [REDACTED:openai] can you test it?
trace input: ANTHROPIC_API_KEY=[REDACTED:anthropic]
plain line, nothing to hide

redact tests: all passed
```

The line around the key stays readable, so a human debugging the log can still see what happened. The label names the provider, so you know which console to open. Two cautions. First, a redaction filter is a net, not a wall: it only catches the shapes you taught it. PostHog says some secrets were in "plain destination fields, such as a custom webhook header," and no key-prefix pattern will catch a database password or a webhook secret. Second, put the same step in front of anything that sends traces to another tool, not only in front of your own log files. PostHog says its fix is to add a step that removes keys and passwords before AI events are stored, and that is the right place for it.

![Three step cards: scan, with 7 hits and 6 distinct keys on the fixture; redact, with the REDACTED label and all tests passed; rotate, revoke then replace.](/img/posthog-329-ai-keys-plain-text-traces-scan-your-logs-3.png)

## Check 3: rotate the key, do not just delete the line

If the scan finds a real key, deleting the log line is not the fix. You do not know who has already copied that line. It can be in a backup, in a log shipper's buffer, or in a summary a job wrote from it, which is exactly how PostHog's own AI features ended up holding copies. Treat the key as leaked.

1. **Find the key in the provider console.** xAI's documentation shows console keys as `xai-` followed by masked characters and four visible ones, and PostHog's own emails give the last four characters of each key, so the last 4 from the scan is a way to match a key to its console entry. Not every console shows the same hint. If yours does not, match by name and creation date.
2. **Revoke it at the provider.** This is the step that matters. A revoked key is useless to whoever has it.
3. **Create a replacement and update the one place that should use it.** Keep it in an environment variable or a secrets store, not in a prompt, a form or a ticket.
4. **Look at the key's usage.** If the console shows usage you do not recognize, that is the sign someone ran models on your account.
5. **Then clean the log.** Remove or redact the line so the next backup does not carry it forward.

If the key belonged to a user of your product, it is theirs to revoke. Tell them which provider and the last 4 characters, which is what PostHog's emails do, and never include the key itself in the message.

## Where this lands in a Laravel app

{{< field-note title="Field note" >}}
On a Laravel and Vue SaaS codebase, the same prompt text has more places to settle than one log file. Exceptions and anything you pass to `Log::info()` go to your configured log channels, and Laravel's docs say the default is a `stack` channel that gathers the channels you list, so check where yours really ends up: a file, syslog or a Slack webhook. A queued job that fails more times than its limit is inserted into the `failed_jobs` table, and a fresh Laravel app's migration gives that table a `payload` column and an `exception` column, both long text, so the job's input and its error text are stored there. If you run Telescope, its docs show a default filter that records reportable exceptions and failed jobs outside the local environment, so a key that reaches an exception message is recorded there too. And whatever observability tool you use stores what you send it. I keep a rule from maintenance work: the question is not whether a feature demos well, it is whether what it recorded survives a handoff to the next engineer and a breach of the next vendor.
{{< /field-note >}}

The failure table is the one people forget, so here is a check for it. This query returns the id and time of failed jobs whose payload or error text contains a key prefix, and it never selects the payload itself.

```python
PREFIXES = ["sk-ant-", "sk-proj-", "sk-or-v1-", "AIza", "gsk_", "xai-"]
where = " OR ".join(f"payload LIKE '%{p}%' OR exception LIKE '%{p}%'" for p in PREFIXES)
sql = f"SELECT id, failed_at FROM failed_jobs WHERE {where} ORDER BY id"
```

I ran it against an in-memory SQLite table with the same columns as the Laravel table, four rows, two of them containing fake keys (one in a payload, one in an exception message):

```text
suspect row: (2, '2026-12-11 09:20:00')
suspect row: (3, '2026-12-11 22:05:00')
```

Both planted rows came back, the other two did not. I ran it on SQLite, not on MySQL or PostgreSQL, so run it on a copy first. Two notes: in `LIKE`, the underscore matches any single character, so `gsk_` is a loose match, and `AIza` is case-insensitive on some databases. That is fine for a first pass, because a human looks at the few rows that come back. Take the result into the scan above: export the row's payload to a file you control and scan the file, so the key never prints in your terminal history.

If you want more reading on keeping a Laravel app's own secrets out of reach, [the post on the three requests to run against your own `.env` and log file](/blog/laravel-env-log-credential-targets-three-requests/) covers the other side of this: what an outsider can fetch. The [Laravel and Vue SaaS notes](/laravel-vue-saas/) collect more of this kind of check.

## Why this matters more when an AI agent works for you

A coding agent reads and writes text all day, and everything it reads can end up in its history. [Claude Code's sandbox now hides saved SSH and cloud logins](/blog/claude-code-sandbox-hides-ssh-cloud-logins/) from commands it runs, and that is a good change, but it is about files on disk. A key you paste into the chat yourself is not a file on disk, and neither is a key that shows up in a log the agent opens. The history file is the other place the key lives. If you run an agent, the check in this post applies to its history as well as to your app.

The same habit shows up in [the hidden note GitLab put on issue pages](/blog/gitlab-issue-page-hidden-note-for-ai-agents/): sort what your agent reads into what you wrote, what your team wrote, and what someone else wrote. Add one more pile to that sort: what the agent writes down. Both the [AI agent operations notes](/ai-agent-operations/) and the [developer tools notes](/developer-tools/) have more of these habits.

## What this post is not saying

- It is not saying PostHog was careless. I read their account; I did not audit anything, and they say the attacker chained several bugs.
- It is not saying your keys have leaked. It is saying you can look in ten minutes, and the look is cheap.
- It is not saying the scanner catches everything. It knows six shapes, one of them loose, and a secret with no recognizable prefix passes straight through.
- It is not a statement of how any provider formats its keys today. I used a scanner's rules and provider pages, and formats change.
- It is not advice to stop logging prompts. It is advice to decide what a log is allowed to hold before someone else decides for you.
- It is not a result about every AI agent. One agent, one day, no real key found, one false positive.

## What you should do Monday morning

1. **Write down where AI-feature text is stored.** Use the table above: app logs, failed-job tables, trace tools, query history, chat exports, agent history, backups. Note the file type of each one, and look for database files that a folder scan skips.
2. **Run the grep line on your log folders.** It prints only file names.
3. **Run `keyscan.py` on each place, passing file paths directly for any `.db` file.** Write down the counts and the date. Open nothing beyond the length and last 4 characters.
4. **For every hit that is not a placeholder, revoke the key at the provider first.** Then replace it, then clean the log.
5. **Add the redaction filter** in front of your log handlers and in front of anything that exports traces. Put the redact test in your CI so a change to the filter cannot quietly remove it.
6. **Open your trace or observability tool's settings.** Find out if it stores full prompts and whether it can redact keys before storing them. If it cannot, decide who owns that risk.
7. **Remove what you no longer use.** PostHog's own list says to delete personal API keys that are no longer in use and to remove unused members and connected services.
8. **Set a rerun date.** Run the scan weekly from a scheduled job and let the exit code tell you when something new shows up.

If you like checks of this size, [how to check your Antigravity quota](/blog/antigravity-custom-agents-quota-one-task-check/) has the same "read the source, then measure one real thing" shape, and [start here](/start-here/) collects the rest.

## Further reading

{{< source href="https://posthog.com/blog/posthog-attack-dec-2026" label="PostHog Security Team: PostHog got attacked. Here's what we're doing about it (Dec 11, 2026)" >}}

{{< source href="https://github.com/gitleaks/gitleaks/blob/master/config/gitleaks.toml" label="gitleaks default config: the rules for Anthropic, Google and OpenAI key shapes" >}}

{{< source href="https://openrouter.ai/docs/api_reference/authentication" label="OpenRouter docs: API authentication" >}}

{{< source href="https://console.groq.com/docs/production-readiness/security-onboarding" label="Groq docs: security onboarding" >}}

{{< source href="https://docs.grok.com/overview" label="xAI Grok API documentation: overview" >}}

{{< source href="https://laravel.com/docs/13.x/queues#dealing-with-failed-jobs" label="Laravel docs: dealing with failed jobs" >}}
