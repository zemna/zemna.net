---
title: "GitHub CLI Tokens Now Expire: What gh auth logout Breaks"
date: 2026-12-19T07:00:00+07:00
draft: false
slug: "github-cli-logout-kills-saved-token-copies"
description: "GitHub CLI 2.108 gives new sign-ins tokens that expire. Logging out revokes the old token, so find every script that saved a copy first."
answer: "From version 2.108, GitHub CLI asks for short-lived tokens when you sign in through the browser. Old sign-ins do not change until you run `gh auth logout` and `gh auth login`. Logging out revokes the old token, so any script or `.env` file with a copy of it stops working. Find those copies first, and make scripts call `gh auth token` each time."
topics: ["developer-tools"]
tags: ["github-cli", "gh-auth", "expiring-tokens", "oauth", "secrets", "ci", "deploy-scripts", "agent-ops"]
cover: /covers/github-cli-logout-kills-saved-token-copies.png
seo:
  primaryQuery: "gh auth logout expiring tokens GitHub CLI 2.108 saved token copy"
  secondaryQueries:
    - "does gh auth logout revoke my token and break scripts"
    - "how to find a saved GitHub CLI token in scripts and dotfiles"
    - "gh auth token expiring token script best practice"
---

Picture the oldest script in your deploy folder. One afternoon, long ago, someone pasted a GitHub token near the top, and the script has worked every night since. Nobody thinks about that line.

On Dec 16 GitHub published advice that leads straight to it. GitHub CLI now asks new sign-ins for short-lived tokens, and GitHub's advice for everyone already signed in is to sign out and sign in again. Signing out revokes the old token. Any script that kept a copy of it stops working at that moment, often inside a job nobody is watching, with no hint about which line is old.

The question is not whether short-lived tokens are better. They are. The question is who finds the pasted copies before the day you follow GitHub's advice.

<!--more-->

{{< note type="note" title="Written Dec 19 at about 08:00 Jakarta time" >}}
Everything about the change comes from GitHub's changelog, the GitHub CLI docs, the 2.108.0 release notes and the `--help` text of the official 2.108.0 binary, all read this morning. I downloaded that binary into a throwaway folder, checked its SHA-256 against GitHub's checksum file, and ran the commands below with fake values only. I never signed in to a real account, because the browser sign-in cannot run in a scheduled job. So I did not watch a real token expire, refresh or get revoked. Those parts are quotes, and I label them as quotes.
{{< /note >}}

## What GitHub changed, in its own words

The changelog is dated Dec 16 and is short. These are the sentences that matter for your week:

> "Starting with GitHub CLI 2.108, when you sign in with `gh auth login` through the OAuth device flow in your browser, GitHub CLI will request short-lived OAuth access tokens by default."
>
> "Your existing credentials won't automatically change. We strongly recommend that you sign out with `gh auth logout`, then sign in again with `gh auth login` to switch to expiring tokens."
>
> "If a script or extension needs your CLI access token, retrieve it with `gh auth token` when needed instead of caching it. GitHub CLI refreshes the token it manages, but it can't update a copy your script has already saved."

The release notes for 2.108.0 (published Dec 16, 21:45 UTC) say the same and add one line that explains the risk: "`gh auth logout` will safely revoke your never expiring token."

Plain words for a first-year developer. A **token** is a long secret string that tells GitHub "this request is from me". An **expiring** token works for hours and then `gh` swaps it for a fresh one without asking you. A **copy** is that same string sitting anywhere other than where `gh` keeps it: a shell variable in a script, a `.env` file, a CI secret, a note.

Not every token string you own is in play. GitHub's changelog says: "Tokens you supply yourself aren't affected." That splits your secrets into two groups.

| Where a token string lives | What the change does to it |
|---|---|
| `gh`'s own storage (the docs say the OS keyring, or otherwise a plain text configuration file) | `gh` refreshes it for you |
| `GH_TOKEN` holding a personal access token you created | Not affected: you supplied it |
| `GH_TOKEN` or a `.env` line holding what `gh auth token` once printed | A copy. This is the one that breaks |
| A script that runs `gh auth token > some-file` | Writes a copy every time it runs |

The third row is why a plain "search for anything that looks like a token" is not enough. A personal access token and a pasted copy of your login token look alike. Only one of them dies when you sign out.

![Three ways a GitHub CLI credential stops working: a saved copy ages out, you sign out, or gh is killed mid-refresh, with the GitHub source for each](/img/github-cli-logout-kills-saved-token-copies-1.png)

## Why a copy is the thing that breaks

Two sentences from GitHub's own pages describe the two ways, and they are worth reading slowly.

The `gh auth logout --help` text of 2.108.0 says: "Copies of the same token used elsewhere stop working. Independently issued tokens are not revoked." The docs say the same thing from the other side: "Signing out also revokes your current token, so any copies of it stop working."

That is the first break, and it is the one you cause yourself, on purpose, by following the advice.

The second break needs no action from you. The docs describe the new kind of token: "The access token expires within hours." And they say what a script should do about it: "Because an expiring access token is short-lived, run `gh auth token` each time a script or tool needs a token, instead of storing its output and reusing it." A copy of an expiring token is a clock that is already running.

Existing sign-ins "keep working as they are" per the docs, so nothing breaks on the day you upgrade. That is exactly what makes this easy to miss. The break arrives on the day someone follows the advice, weeks later, from a different person's keyboard than the one who pasted the line.

## The check: which files hold the token gh holds right now

The check is a short Python script. It asks `gh` for the token it holds with `gh auth token --no-refresh` (the help text for that flag says "Do not automatically refresh an expired token", so the check reads the token and does not rotate it). Then it looks for that exact string in files under the folders you name. It never prints a token. It prints a file name, a line number and a rule name.

It also runs four lead rules that need no token. They catch token-shaped text, a literal `GH_TOKEN=` line, a script that saves the output of `gh auth token` to a file, and a script that runs `gh` or `git` under `timeout`. The last rule needs its own section below.

```python
#!/usr/bin/env python3
"""find_gh_token_copies.py - list files that keep a copy of the token gh holds right now.

Usage: python3 find_gh_token_copies.py ROOT [ROOT ...] [--gh /path/to/gh]
It never prints a token. It prints file:line and a rule name only.
Run it BEFORE `gh auth logout`, because logout revokes the token it finds.
"""
import os, re, subprocess, sys

SKIP_DIRS = {".git", "node_modules", "vendor", ".venv", "__pycache__"}
MAX_BYTES = 1_000_000

def current_token(gh):
    # --no-refresh: read what is stored now, do not rotate it. No timeout on purpose:
    # gh help says not to kill a command that may refresh credentials.
    p = subprocess.run([gh, "auth", "token", "--no-refresh"], capture_output=True, text=True)
    return p.stdout.strip() if p.returncode == 0 else ""

SHAPES = re.compile(r"\b(?:gh[opusr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})")
LITERAL_ENV = re.compile(r"\b(?:GH_TOKEN|GITHUB_TOKEN|GH_ENTERPRISE_TOKEN)\s*[=:]\s*[\"']?[A-Za-z0-9_\-]{16,}")
SAVED_OUTPUT = re.compile(r"gh\s+auth\s+token[^\n]*(?:>>?|\|\s*tee)\s*\S+")
KILLED_GH = re.compile(r"\btimeout\s+\d+\S*\s+(?:sudo\s+)?(?:gh|git)\b")

def scan(roots, token):
    hits, files = [], 0
    for root in roots:
        for dp, dn, fn in os.walk(root):
            dn[:] = [d for d in dn if d not in SKIP_DIRS]
            for name in fn:
                path = os.path.join(dp, name)
                try:
                    if os.path.getsize(path) > MAX_BYTES:
                        continue
                    data = open(path, "rb").read()
                except OSError:
                    continue
                if b"\0" in data:
                    continue
                files += 1
                for i, line in enumerate(data.decode("utf-8", "replace").splitlines(), 1):
                    if token and token in line:
                        hits.append((path, i, "copy-of-current-token"))
                    if SHAPES.search(line):
                        hits.append((path, i, "token-shaped-text"))
                    if LITERAL_ENV.search(line):
                        hits.append((path, i, "literal-token-env"))
                    if SAVED_OUTPUT.search(line):
                        hits.append((path, i, "gh-auth-token-saved-to-file"))
                    if KILLED_GH.search(line):
                        hits.append((path, i, "gh-or-git-under-timeout"))
    return files, hits

if __name__ == "__main__":
    args = sys.argv[1:]
    gh = "gh"
    if "--gh" in args:
        k = args.index("--gh"); gh = args[k + 1]; del args[k:k + 2]
    token = current_token(gh)
    print("token_found_in_gh:", bool(token), "| length_ok:", len(token) >= 16)
    files, hits = scan(args, token if len(token) >= 16 else "")
    print("files_scanned:", files)
    seen = set()
    for path, ln, rule in hits:
        if (path, ln, rule) not in seen:
            seen.add((path, ln, rule)); print(f"{rule}\t{path}:{ln}")
    print("hits:", len(seen))
```

Run it in a shell where no token variable is set. I tested why: with `GH_TOKEN` set to a fake value, `gh auth token` printed that fake value, not whatever was stored. The docs agree: "When one of these variables is set, GitHub CLI uses it instead of any stored credentials and does not write the token to disk." If your shell exports `GH_TOKEN`, the scan would look for the wrong string.

```bash
unset GH_TOKEN GITHUB_TOKEN GH_ENTERPRISE_TOKEN
python3 find_gh_token_copies.py ~/deploy ~/.config ~/dotfiles ~/projects/*/scripts
```

With nothing stored and no variable set, my 2.108.0 binary answered `no oauth token found for github.com` and exit code 1. The script then runs only the four lead rules and says `token_found_in_gh: False`. Treat that output as "leads", not as proof.

## What it printed on a fixture

I built a folder of six files with fake values only and set `GH_TOKEN` to a fake string so `gh auth token` had something to return. Two files were meant to stay quiet: a script that reads the token inline each time (`$(gh auth token)`) and a notes file with nothing in it. The other four were meant to trip a rule.

```text
token_found_in_gh: True | length_ok: True
files_scanned: 6
copy-of-current-token	fixture/dotfiles/.env.local:1
literal-token-env	fixture/dotfiles/.env.local:1
token-shaped-text	fixture/dotfiles/old-notes.yml:1
gh-or-git-under-timeout	fixture/deploy/nightly.sh:2
gh-auth-token-saved-to-file	fixture/deploy/release.sh:2
hits: 5
```

All five planted problems were reported, and the two clean files printed nothing. Run again with the fake variable removed, it printed four hits, because the exact-match rule is the one that needs a token from `gh`. That one rule is what separates a copy of your login from a token you made yourself.

![The fixture run: four problem files flagged by five rules, two clean files silent](/img/github-cli-logout-kills-saved-token-copies-2.png)

Here is how to read each rule.

| Rule | What a hit proves | What to do |
|---|---|---|
| `copy-of-current-token` | This file holds the exact string `gh` holds now. Logout will break it | Change the file to read the token when it needs it |
| `literal-token-env` | A token is written into a variable assignment. Could be a personal access token you made, which is unaffected | Check where the value came from before you touch it |
| `token-shaped-text` | Text that looks like a GitHub token. A lead only | Same check |
| `gh-auth-token-saved-to-file` | The script writes a fresh copy on every run | Replace the redirect with a variable that dies with the process |
| `gh-or-git-under-timeout` | A wrapper can kill `gh` or `git` mid-run | Read the next section |

One honest limit. The exact-match rule finds copies of the token `gh` holds today. A copy of an older token, from before your last refresh, will not match. Only the lead rules can catch those. This is a first sweep, not an audit.

## Do not put a stopwatch on gh

The fifth rule comes from a sentence in the `gh auth login --help` text of 2.108.0: "Expiring credentials are rotated on every refresh, so scripts and tools should not kill commands that may refresh them, including git operations, after a short timeout; interrupting a refresh can lose the credential and require logging in again."

The `gh auth token --help` text repeats it for that command: "interrupting it in the middle of a refresh can lose the credential and require logging in again."

Read that as a rule for wrappers. A line such as `timeout 5 gh api user` in a nightly job looks careful: it will not hang forever. With rotating credentials, it is the line that can cost you a sign-in. My fixture file `nightly.sh` has exactly that line and the scanner flagged it. I cannot show you the loss itself: I had no real expiring token to refresh, so this is GitHub's warning, and my reading of what it means for a `timeout` wrapper. The wrapper that protects you from a hung job now needs a longer limit, or a different kind of protection.

## What a safe script looks like

Three patterns cover most deploy scripts. They are ordered from best to last resort.

**Let `gh` make the call.** If the script only needs GitHub data, it does not need the token at all.

```bash
#!/usr/bin/env bash
set -euo pipefail
# gh reads and refreshes its own credential. Nothing is saved.
gh api user --jq .login
```

**Ask for the token at the moment of use.** If the script must hand a token to `curl` or another tool, keep it in a variable that dies with the process.

```bash
#!/usr/bin/env bash
set -euo pipefail
token="$(gh auth token)"          # set -e stops here if gh fails
curl -fsS -H "Authorization: Bearer ${token}" https://api.github.com/user
unset token
```

**In CI, use the token the workflow already has.** The docs show this for GitHub Actions:

```yaml
steps:
  - name: List open issues
    env:
      GH_TOKEN: ${{ github.token }}
    run: gh issue list --repo ${{ github.repository }}
```

Sometimes none of these fit. The docs name the case themselves: "You may need a non-expiring token, for example if a tool reads your token once and keeps using it, or if you share the same GitHub CLI configuration across several machines or containers." For that, `gh auth login --no-expiring` signs in with a non-expiring token. To make it the default, run `gh config set expiring_credentials disabled`. I ran that second command against a throwaway config folder. `gh config get expiring_credentials` printed `enabled` before and `disabled` after, and the folder's `config.yml` held the new line. That proves the setting exists and sticks. It does not prove what a real sign-in then does.

If you use Git over HTTPS, the changelog says to run `gh auth setup-git` so `gh` becomes your credential helper and can refresh tokens for Git, and it recommends "Git 2.46 or later". The host I write on has Git 2.47.3, which is above that floor. Check yours with `git --version`.

## The order I would switch in

The order matters more than any single command. Signing out first is the step you cannot take back, so it goes late.

![Five steps in order: scan, fix, test in a spare config folder, sign out and in, scan again](/img/github-cli-logout-kills-saved-token-copies-3.png)

1. Scan, with no token variable set. Write down every hit, with its owner.
2. Change each real copy to one of the three patterns above. Leave personal access tokens alone unless you want them gone.
3. Try the new sign-in in a spare config folder first: set `GH_CONFIG_DIR` to an empty folder for the test. That is how I kept every probe in this post away from a real config.
4. Run `gh auth logout`, then `gh auth login`. Per the docs, `gh auth status` reports details such as token expiry, so look at it once.
5. Scan again. The exact-match rule now looks for your new token, so it catches a fresh copy made out of habit. A leftover copy of the old token is a dead string that only the lead rules can find, so search for `GH_TOKEN` and `gh auth token` by hand as the last pass.

{{< field-note title="Field note" >}}
On a handoff, the first thing I look for in a Laravel or Vue deploy repository is any line that stores a credential next to the command that uses it. It is a maintenance inventory more than a security audit: each hit has an owner, a reason, and a date when it was last true. I pointed this scanner at the three script folders on the agent host I use for this blog. With no `gh` token to match, only the four lead rules ran. It read 94 files and printed 0 hits. That is a small sample. The host's Git credential store sits outside those folders, a Git credential file is not a copy from `gh auth token`, and `gh` is not installed on the host at all. A clean result there says the scripts are tidy, not that the change cannot hurt you. Your folders will not look like mine.
{{< /field-note >}}

## What I did and did not verify

- Read live on Dec 19: GitHub's changelog (Dec 16, 21:58 UTC), the GitHub CLI authentication docs, and the v2.108.0 release notes.
- Ran: the official `gh` 2.108.0 Linux binary, with its checksum matched to GitHub's published file, in a throwaway folder. I read `auth login`, `auth token`, `auth status` and `auth logout` help text, set and read `expiring_credentials`, and saw `no oauth token found for github.com` with nothing stored. With a fake `GH_TOKEN`, `gh auth token` printed that fake value.
- Ran: the scanner on a six-file fixture with fake values, and on three of my own script folders (94 files, 0 hits, lead rules only because no `gh` login exists there).
- Not done: any real sign-in, any real refresh, any real revoke. I did not see an expiring token, a rotation, or a script failing after logout. Those facts are GitHub's, quoted above.
- Not claimed: that any reader uses `gh` in scripts, that any specific tool keeps a copy, or how GitHub Enterprise Server below 3.23 behaves beyond the changelog line that it falls back to a non-expiring token.

## What you should do Monday morning

1. Open a terminal and run `gh --version`. If it is below 2.108.0, the new default has not reached you yet. If it is 2.108.0 or newer, your next new sign-in is an expiring one.
2. Run `unset GH_TOKEN GITHUB_TOKEN`, then the scanner over your deploy, dotfile and CI-helper folders. Write each hit in one line with who owns it.
3. Fix every `gh-auth-token-saved-to-file` hit first. Those scripts create a new copy every time they run, so cleaning the old copies does nothing.
4. Search your wrappers for `timeout` in front of `gh` and `git`. Raise the limit or remove it before you move to expiring tokens.
5. Only then sign out and in. Keep the opt-out in your pocket: `gh auth login --no-expiring` for the one tool that truly cannot re-read a token.

If you run coding agents that call `gh`, the same scan belongs in your agent setup. See [Claude Code's sandbox hides your SSH and cloud logins](/blog/claude-code-sandbox-hides-ssh-cloud-logins/) for what a tool can and cannot see, and [the Node 26 version-check post](/blog/node-26-json-parse-flaw-check-that-stops-a-build/) for the same idea of a check that fails a job instead of printing a warning. More posts like this live under [Developer tools](/developer-tools/) and [AI agent operations](/ai-agent-operations/), and [Start here](/start-here/) explains how the site is organized.

## Further reading

{{< source href="https://blog.github.com/changelog/2026-12-16-github-cli-expiring-tokens-by-default-for-new-logins-ga/" label="GitHub changelog: GitHub CLI, expiring tokens by default for new sign-ins (Dec 16, 2026)" >}}

{{< source href="https://docs.github.com/en/github-cli/github-cli/authenticating-with-github-cli" label="GitHub Docs: Authenticating with GitHub CLI" >}}

{{< source href="https://github.com/cli/cli/releases/tag/v2.108.0" label="cli/cli release v2.108.0: new logins use expiring credentials by default" >}}
