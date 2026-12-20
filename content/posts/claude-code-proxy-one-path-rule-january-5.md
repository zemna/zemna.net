---
title: "Your Proxy May Allow Only One Claude Code Path. Anthropic Says More Are Coming From January 5"
date: 2026-12-20T07:00:00+07:00
draft: false
slug: "claude-code-proxy-one-path-rule-january-5"
description: "Claude Code release notes say model requests now use paths under /v1/messages/, for every paid plan behind a proxy from January 5. A rule that allows only the exact path will refuse them. A scanner and a stand-in test show how to check."
topics: ["ai-agents"]
tags: ["claude-code", "proxy", "gateway", "nginx", "allowlist", "opus-4-1", "agent-ops", "config-audit"]
cover: /covers/claude-code-proxy-one-path-rule-january-5.png
seo:
  primaryQuery: "claude code proxy /v1/messages prefix rule january 5 2027"
  secondaryQueries:
    - "claude code behind corporate proxy allowlist /v1/messages/"
    - "nginx location exact match vs prefix claude code gateway"
    - "claude opus 4.1 retirement bedrock january 8 2027 check settings"
---

Picture the proxy file your company set up for AI tools. Somebody read the vendor docs once, saw one URL, and wrote one rule: allow this exact path, deny the rest. It has worked quietly for months, and nobody has opened it since.

On Dec 17 Anthropic put a sentence in the Claude Code release notes that touches that file. Some model requests now go to paths *under* `/v1/messages/`, not only to `/v1/messages`. From January 5 the same will be true for every paid plan that sits behind a proxy or a custom certificate. A rule that matches the exact path says no to the new ones.

The question is not whether your proxy is well built. The question is whether the rule says "this path" or "this path and everything under it", and whether anyone wrote down which one. A two-minute search answers it, and it is cheaper before January 5 than after.

<!--more-->

{{< note type="note" title="Written Dec 20 at about 08:00 Jakarta time" >}}
Everything Anthropic says comes from the GitHub release pages for 2.1.352 and 2.1.353, which I read this morning. nginx and Envoy wording comes from their own documentation pages, read the same morning. I installed 2.1.351 and 2.1.353 into throwaway folders and pointed both at a local stand-in server that refuses every request, so no real Anthropic account, proxy or token was touched. What that run did and did not show is in its own section. I never saw the new sub-paths on the wire.
{{< /note >}}

## What Anthropic wrote, in its own words

The release notes are long. Four lines matter if your Claude Code traffic goes through something you or your company run.

From the 2.1.352 release, published Dec 17 at 18:35 UTC:

> "Changed Pro, Max and Ultra sessions with custom certificate or TLS settings: some model requests now use paths under `/v1/messages/`. Proxy rules should match the `/v1/messages` prefix"

> "Changed soon (January 5, 2027 or later): all paid subscriptions behind a proxy or custom CA will send some requests to paths under `/v1/messages/`. Proxy rules should match the `/v1/messages` prefix"

From the 2.1.353 release, published Dec 18 at 20:34 UTC:

> "Changed `x-api-key` on requests with `ANTHROPIC_AUTH_TOKEN` and a custom `ANTHROPIC_BASE_URL`: only `ANTHROPIC_API_KEY`, `apiKeyHelper` or a custom header sets it; set one if your proxy answers 401"

> "Added retirement warnings for Claude Opus 4.1, which retires on Bedrock on January 8, 2027 and was retired on Vertex on September 14, 2026; use `/model` to switch"

There is one more line in 2.1.353 that is easy to skip and that a proxy owner will recognize: "Fixed organization policy and managed settings not loading behind proxies that reset connections sent with `Proxy-Connection: close` or without ALPN". I did not test that one and I only quote it.

Here is what the notes do **not** say. They do not name the new paths, so I cannot tell you what comes after `/v1/messages/`. They do not say how many requests move. "Some" is their word. Treat any blog post that lists the new paths, including this one, as a guess unless it shows a capture from a real session.

## The clocks

Counted from Dec 20, the day I wrote this:

| Date | What happens | Days left |
|---|---|---|
| Already live | Pro, Max and Ultra sessions with custom certificate or TLS settings use paths under `/v1/messages/` | 0 |
| Jan 5, 2027 or later | Every paid subscription behind a proxy or custom CA does the same | 16 |
| Jan 8, 2027 | Claude Opus 4.1 retires on Bedrock | 19 |

Note the words "or later" on the January 5 row. Anthropic did not promise that date for the change. It promised the change would not come before it. Plan for the 5th, and be glad if it slips.

![A timeline from Dec 20 with three dates: live now, January 5 or later in 16 days, and January 8 in 19 days](/img/claude-code-proxy-one-path-rule-january-5-1.png)

## Why the rule shape is the whole story

A proxy rule can be written two ways, and the two read almost the same.

- **Exact:** "the path must equal `/v1/messages`." Anything longer is refused.
- **Prefix:** "the path must start with `/v1/messages`." Anything longer is accepted.

Both web servers I looked at describe the difference in their own words. nginx: "using the “ = ” modifier it is possible to define an exact match of URI and location." Envoy, for a route `path` field: "the route is an exact path rule meaning that the path must exactly match the :path header once the query string is removed", and for `prefix`: "the prefix must match the beginning of the :path header."

So `location = /v1/messages` in nginx, `path: "/v1/messages"` in Envoy and a `^...messages$` regular expression in Squid all say "exact". Each of them refuses `/v1/messages/anything`.

I have no nginx, Squid or Envoy on this machine, so I wrote a small stand-in in Python that applies one rule shape and answers 200 or 403. The sub-path `/v1/messages/example` is a made-up name, because Anthropic gave none.

```text
rule=exact   POST /v1/messages           -> 200
rule=exact   POST /v1/messages/example   -> 403
rule=prefix  POST /v1/messages           -> 200
rule=prefix  POST /v1/messages/example   -> 200
```

That is a toy, and it proves one thing only: an exact rule that works today says nothing about tomorrow's longer paths. It does not prove what any real proxy of yours does. Your proxy may normalize paths, strip a prefix before matching, or sit behind a second rule I cannot see.

![A grid showing an exact rule answers 200 then 403 for the two paths, and a prefix rule answers 200 for both](/img/claude-code-proxy-one-path-rule-january-5-2.png)

## A scanner for the rule and the model name

A person can grep for this, and should. A script is better for the second pass, because it also checks the model name from the Opus 4.1 line and prints the day counts. It only reads files. It changes nothing and calls nothing.

```python {linenos=inline}
#!/usr/bin/env python3
"""claude_proxy_audit.py - read-only scan of config files for two things:
  1. proxy / allowlist rules that match ONLY the exact path /v1/messages
  2. saved model names that point at Claude Opus 4.1"""
import re, sys, datetime
from pathlib import Path

RULES = [
    ("exact-path-nginx",  re.compile(r"location\s*=\s*/v1/messages\s*\{?\s*$")),
    ("exact-path-regex",  re.compile(r"\^?[^\s\"']*/v1/messages\$")),
    ("exact-path-equals", re.compile(r"""(==|\bis\b|exact\s*:|path\s*:)\s*["']?/v1/messages["']?\s*[,)}]?\s*$""")),
    ("opus-4-1-model",    re.compile(r"opus-4[-.]1", re.I)),
]
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv"}

def files(roots):
    for r in roots:
        p = Path(r).expanduser()
        if p.is_file():
            yield p
        elif p.is_dir():
            for f in p.rglob("*"):
                if f.is_file() and not (set(f.parts) & SKIP_DIRS):
                    yield f

def main(argv):
    if not argv:
        print("usage: claude_proxy_audit.py PATH [PATH ...]")
        return 2
    hits, scanned = [], 0
    for f in files(argv):
        try:
            if f.stat().st_size > 1_000_000:
                continue
            lines = f.read_text(errors="strict").splitlines()
        except (UnicodeDecodeError, OSError):
            continue
        scanned += 1
        for n, line in enumerate(lines, 1):
            for name, rx in RULES:
                if rx.search(line.strip()):
                    hits.append((str(f), n, name, line.strip()[:110]))
    for path, n, name, text in hits:
        print(f"{path}:{n}  {name}  | {text}")
    today = datetime.date.today()
    for label, d in (("proxy path change (Anthropic: 'January 5, 2027 or later')", datetime.date(2027, 1, 5)),
                     ("Opus 4.1 retires on Bedrock", datetime.date(2027, 1, 8))):
        print(f"{label}: {(d - today).days} days from {today}")
    print(f"scanned {scanned} files, {len(hits)} hits")
    return 1 if hits else 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
```

I built a fixture of six small files with fake content: two nginx configs (one exact, one prefix), a Squid line, an Envoy-style route file, a Claude settings file with an Opus 4.1 model id, and one clean `.env`. The scanner printed:

```text
fixture/gateway-routes.yaml:3  exact-path-equals  | path: "/v1/messages"
fixture/claude-settings.json:2  opus-4-1-model  | "model": "claude-opus-4-1-20250805",
fixture/nginx-exact.conf:4  exact-path-nginx  | location = /v1/messages {
fixture/squid.conf:1  exact-path-regex  | acl claude_api url_regex ^https://api\.anthropic\.com/v1/messages$
proxy path change (Anthropic: 'January 5, 2027 or later'): 16 days from 2026-12-20
Opus 4.1 retires on Bedrock: 19 days from 2026-12-20
scanned 6 files, 4 hits
```

Four hits out of six files, and the two it skipped were the prefix rule and the clean `.env`, which is the right answer. I also ran it over three of my own folders (my scripts, the zemna.net build scripts and one config file, 58 files together) and it found nothing. That says my own folders have no such rules. It says nothing about yours.

The scanner is a lead generator, not a verdict. It does not know that `^?` in front of a regular expression is a style choice in your tool, and it will miss a rule written as a long list of URLs. A hit means "open this file and read the rule". A silence means "this pattern is not there", which is weaker than "you are safe".

## What the fix looks like, and why it is a decision

Making the rule a prefix is a one-line change. In nginx:

```nginx
# before: only the exact path
location = /v1/messages {
    proxy_pass http://upstream_llm;
}

# after: the path and everything under it
location /v1/messages {
    proxy_pass http://upstream_llm;
}
```

A Squid-style regular expression needs more care, because Squid matches the whole URL, and the old one even refuses a request that carries a query string. This version accepts the path, longer paths under `/v1/messages/` and an optional query. I ran it against five test URLs in Python and it accepted the first three and refused `/v1/messagesX` and `/v1/models`:

```text
^https://api\.anthropic\.com/v1/messages(/[^?]*)?(\?.*)?$
```

I did not run it inside Squid. Treat it as a draft to test, not a drop-in.

The reason this is a decision and not a chore: a prefix rule lets through more than an exact rule. That is the whole point of the change, and it is also exactly what a security owner should approve with open eyes. Allow `/v1/messages` and what lies under it. Do not widen to `/v1/` because it is shorter to type.

{{< field-note title="Field note" >}}
The rule that bites is rarely the one somebody designed. It is the one somebody wrote on a Thursday for the single URL the docs showed, and it then became infrastructure because nothing failed. In Laravel and Vue SaaS work the same shape appears wherever an allow rule was written for one documented URL: webhook allowlists, package-registry mirrors, outbound-proxy lists. The reason is the same each time: the rule encodes what was documented that day, not what the client may do next quarter. The useful habit is boring. Put an owner's name and a date next to every allow rule, and read the vendor's release notes for the word "proxy" before the vendor's change date, not after your first support ticket.
{{< /field-note >}}

## What my two installs did, and what they did not

I wanted to see the new behavior, not only quote it. I installed `@anthropic-ai/claude-code` 2.1.351 and 2.1.353 into two throwaway folders with `npm install --save-exact`. npm skipped the install script, so I ran the package's own `install.cjs` by hand, and each folder then reported its exact version. I pointed both at a local stand-in server through `ANTHROPIC_BASE_URL` and ran `claude -p "say hi"` with a fresh temporary home and telemetry switched off. The stand-in logged the method, the path and which auth headers arrived, then answered 401 to everything. I stopped each run at a 75-second cap.

| Install | Environment | Requests seen | Auth header seen |
|---|---|---|---|
| 2.1.351 | `ANTHROPIC_AUTH_TOKEN` only | 8 × `POST /v1/messages` | `authorization` |
| 2.1.351 | `ANTHROPIC_API_KEY` | 8 × `POST /v1/messages` | `x-api-key` |
| 2.1.353 | `ANTHROPIC_AUTH_TOKEN` only | 8 × `POST /v1/messages` | `authorization` |
| 2.1.353 | `ANTHROPIC_API_KEY` | 8 × `POST /v1/messages` | `x-api-key` |

Read it plainly: **my run showed no difference between the two versions.** Every request went to the exact path `/v1/messages`. No sub-path arrived, which is what I should expect, because the notes tie the new paths to Pro, Max and Ultra logins with custom certificate settings and to paid subscriptions behind a proxy, and a fake token at a local address is neither. The `x-api-key` line from 2.1.353 did not show up either: with a token and a custom base URL both versions sent only `authorization`. Either the older version already behaved that way in my setup, or the change applies to a case I did not build.

So I cannot tell you that the new paths exist from my own capture. I can tell you that Anthropic says so in two release notes, that the exact-versus-prefix difference is real and measured on a stand-in, and that the two installs behave the same on the simplest setup. If your proxy answers 401 after an update, Anthropic's note names the three places a header can come from, and that is the line to read first.

![Two Claude Code installs, 2.1.351 and 2.1.353, sending the same requests and auth headers on the simple setup](/img/claude-code-proxy-one-path-rule-january-5-3.png)

## The model name half of the check

The Opus 4.1 line is a different kind of problem, with the same cure: find what is saved before a date finds it for you. A model id lives in more places than people remember: `~/.claude/settings.json`, a project's `.claude/settings.json`, a shell profile with `ANTHROPIC_MODEL`, a CI variable, a wrapper script an agent runs every night.

```bash
# fast version, no script: model ids and the proxy path, in folders you own
grep -rniE "opus-4[-.]1" ~/.claude ./.claude ~/.zshrc ~/.bashrc 2>/dev/null
grep -rnE "/v1/messages" /etc/nginx /etc/squid ~/gateway 2>/dev/null
```

Anthropic's own words for the fix are short: "use `/model` to switch". The notes say Opus 4.1 was retired on Vertex on September 14, 2026 and retires on Bedrock on January 8, 2027. If you use neither platform, the line is not for you. I did not run any of this against a Bedrock or Vertex account, and I do not claim you use either.

## What I did and did not verify

- Read live on Dec 20: the GitHub release pages for Claude Code 2.1.352 and 2.1.353 (every quote above is copied from them), the Claude Code release feed (2.1.353 is the newest entry), the npm tags (`latest` is 2.1.353, `stable` is 2.1.352), the nginx `location` documentation and the Envoy route documentation.
- Ran: the stand-in gateway, the scanner on a six-file fixture and on three of my own folders, the Squid regular expression on five test URLs, and two real Claude Code installs against a refusing local server.
- Not done: any capture of a real session through a real proxy, any request to a path under `/v1/messages/`, any Bedrock or Vertex call, any run inside nginx, Squid or Envoy.
- Not claimed: that any reader uses a proxy, a custom certificate or Opus 4.1, what the new paths are called, or that January 5 is the day it will happen. "Or later" is Anthropic's phrase.

## What you should do Monday morning

1. Ask one question out loud: does any proxy, firewall or gateway sit between your laptops or build servers and the Claude API? If the answer is no, stop here and spend the saved time elsewhere.
2. If yes, find the file that holds the rule. Run the scanner over it, or `grep -rn "/v1/messages"` where the file lives. Write one line: file, rule, who owns it.
3. Read the rule. If it says "equals" or ends the pattern with `$`, it is exact. Ask the owner whether to change it to "starts with `/v1/messages`". Do not widen to `/v1/`.
4. Test the change on a copy first, with a stand-in like mine or a staging proxy, using any path under `/v1/messages/`. Do not trust a diff you did not run.
5. Search your saved settings and wrappers for the Opus 4.1 name. If you find one, pick the replacement with `/model` and write the swap date next to January 8.
6. Put January 5 and January 8 in the team calendar, with the words "or later" on the first one. Then read the next Claude Code release notes for the word "proxy".

If you run coding agents unattended, the same discipline belongs in your agent setup. See [Claude Code's sandbox hides your SSH and cloud logins](/blog/claude-code-sandbox-hides-ssh-cloud-logins/) for what the tool can and cannot reach, [a nightly Claude Code job can exit 0 and skip the step](/blog/claude-p-exit-0-skipped-step/) for the next failure after an allowlist change, and [the GitHub CLI token-copy scanner](/blog/github-cli-logout-kills-saved-token-copies/) for the same "find the copy before the date" method. More on running agents in production lives on the [AI agent operations](/ai-agent-operations/) page.

## Further reading

{{< source href="https://github.com/anthropics/claude-code/releases/tag/v2.1.352" label="Claude Code release 2.1.352 (Dec 17, 2026): the /v1/messages prefix notes" >}}

{{< source href="https://github.com/anthropics/claude-code/releases/tag/v2.1.353" label="Claude Code release 2.1.353 (Dec 18, 2026): Opus 4.1 retirement warnings and the x-api-key note" >}}

{{< source href="https://nginx.org/en/docs/http/ngx_http_core_module.html" label="nginx documentation: the location directive and exact matches" >}}

{{< source href="https://www.envoyproxy.io/docs/envoy/latest/api-v3/config/route/v3/route_components.proto" label="Envoy documentation: route match, path versus prefix" >}}
