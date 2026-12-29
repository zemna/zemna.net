---
title: "Claude Code's Sandbox Now Hides Your SSH and Cloud Logins. Here Is What That Does Not Cover"
date: 2026-12-10T07:00:00+07:00
draft: false
slug: "claude-code-sandbox-hides-ssh-cloud-logins"
description: "Since the Dec 9 release, Claude Code's sandbox hides ~/.ssh, ~/.aws and other login folders from shell commands by default. What it hides, what it leaves in reach, and a one-hour check with two small scripts."
topics: ["developer-tools"]
tags: ["claude-code", "sandbox", "ssh-keys", "aws-credentials", "coding-agents", "agent-permissions", "managed-settings", "secrets"]
cover: /covers/claude-code-sandbox-hides-ssh-cloud-logins.png
seo:
  primaryQuery: "claude code sandbox hides ssh keys"
  secondaryQueries:
    - "claude code sandbox.filesystem.allowRead ~/.aws"
    - "claude code sandbox.credentials.preset none"
    - "claude code sandbox git push ssh permission denied"
---

Late on Dec 9 (20:25 UTC), Anthropic shipped a new Claude Code release with a few lines in the notes that matter to anyone who has turned on the built-in sandbox: shell commands the agent runs no longer read your saved SSH keys, cloud logins and similar files by default.

That is a good change. It is also the kind of change that shows up as a broken `git push` on a Thursday afternoon, with no obvious reason, and a teammate who answers "it worked yesterday."

So I read the release notes and the sandbox documentation page this morning, and wrote two small scripts to answer two questions you can ask about your own machine in a few minutes: *which of my logins are now out of the agent's reach*, and *which are still within it*. The second question is the one that matters more, because the answer is longer than most people expect.

<!--more-->

The judgment I keep coming back to when a tool adds a safety default: the question is not whether the default is good, it is whether you know the edges of it. A fence you cannot draw on a piece of paper is a fence you will trust too much.

## What the release says, and what it does not

The release is [v2.1.341 of Claude Code](https://github.com/anthropics/claude-code/releases/tag/v2.1.341). I read the whole body. Three lines are about this topic. In the notes' own words:

- "Changed sandboxed commands to no longer read saved SSH, cloud and similar logins by default; allow one with `sandbox.filesystem.allowRead`, or all with `sandbox.credentials.preset` set to `"none"`"
- "Changed for Claude Desktop admins: hiding saved logins is paused in Desktop, except with telemetry off, or on third-party providers where Claude Code's own settings turn on the sandbox"
- "Changed for Claude Desktop admins: to keep access, set `sandbox.credentials.preset` to `"none"` in managed settings; without `parentSettingsBehavior: "merge"`, any setting there turns the sandbox off"

The release notes are short on detail, so I opened the [sandboxing documentation page](https://code.claude.com/docs/en/sandboxing), which has a section called "Credentials hidden by default." It says the feature needs "Claude Code v2.1.341 or later," and it applies on macOS, Linux and WSL2, including to self-hosted runners.

What neither page tells me, and I will not guess:

- The exact error text a command prints when it hits a hidden file. I did not find it on either page.
- Whether older Claude Code versions are affected. The docs say 2.1.341 or later; that is all.
- How the sandbox treats an ssh-agent socket (the thing `SSH_AUTH_SOCK` points at). The docs talk about files and say environment variables are not covered. They do not discuss agent sockets.
- Anything about other coding agents. This post is about Claude Code only.

## The sandbox in plain words

If you have never turned the sandbox on, here is the short version. Claude Code can run shell commands for you: `npm test`, `git status`, `composer install`. By default those commands run as you, with all your permissions. The built-in sandbox is an optional fence the operating system enforces around those commands. You choose which folders they may write to and which network hosts they may talk to.

You turn it on with the `/sandbox` command inside a session, or with `"sandbox": {"enabled": true}` in your user settings file. If you never did that, this change does not touch you, and the first thing to learn from this post is that you can stop reading the settings sections and go straight to deciding whether you want the fence at all.

If you did turn it on, the new default adds one more rule to the fence: some folders that hold logins now look empty or off-limits to commands that run inside it.

![Two boxes side by side. Inside the fence: Bash, PowerShell and Monitor commands and the processes they start, where login folders are hidden. Outside the fence: the Read, Edit and Write tools, MCP servers and hooks, unsandboxed retries and commands you type with an exclamation mark, where the hidden list does not apply.](/img/claude-code-sandbox-hides-ssh-cloud-logins-1.png)

The right-hand box is the part people skip. The docs are direct about it: the sandbox "covers shell commands only," and the list of hidden logins "applies only to sandboxed commands." Claude's own Read tool, unsandboxed retries and the other things in the right-hand box "can still read these locations." I will come back to that in a moment, because it changes what you should do.

## What is hidden, and what is not

This is the table from the docs, turned into plain words. I kept the paths exactly as the page writes them.

| Credentials | Hidden location |
| --- | --- |
| SSH | `~/.ssh` except `known_hosts`, `allowed_signers`, and up to 100 `*.pub` files |
| AWS | `~/.aws` |
| Google Cloud | `~/.config/gcloud` |
| Azure | `~/.azure` |
| Okta | `~/.okta` |
| Vault | `~/.vault-token` |
| Terraform | `~/.terraform.d/credentials.tfrc.json` and `~/.terraformrc` |
| GnuPG | `~/.gnupg` |
| Claude Code | Its sign-in token files |

Read the SSH row slowly. Only three kinds of files are exempt: `known_hosts`, `allowed_signers` and public keys. My reading is that everything else in `~/.ssh`, including your private keys **and your `config` file**, is hidden. If your deploy command relies on a host alias you defined in `~/.ssh/config`, it loses the alias along with the key. That is my inference from the exemption list, not a sentence on the page.

And this is what the docs say stays readable: "Credentials for npm, the GitHub CLI, Git over HTTPS, Docker, and Kubernetes stay readable, because everyday commands use them." Also not covered: "Environment variables, the macOS Keychain, API keys saved in `~/.claude.json`, and credentials stored in other locations." On WSL2, credentials in your Windows profile are not covered either.

![Two columns. Hidden: SSH keys and config, AWS, Google Cloud, Azure, Okta, Vault token, Terraform credentials, GnuPG. Still readable: known_hosts and .pub files, npm, GitHub CLI, Git over HTTPS, Docker and Kubernetes, environment variables, macOS Keychain, API keys in ~/.claude.json.](/img/claude-code-sandbox-hides-ssh-cloud-logins-2.png)

A short way to hold this in your head: the default hides the **old-fashioned login files that sit in a dot folder**. It does not hide a token that your shell profile exports as a variable, and it does not hide the token your GitHub CLI keeps. If your habit is `export AWS_ACCESS_KEY_ID=...` in a profile script, hiding `~/.aws` protects you from nothing.

## What probably breaks first

The release notes do not list casualties. Here is my guess from the file locations, labeled as a guess. A sandboxed command that needs one of the hidden files will fail where it used to work:

- `git push` or `git pull` over SSH, because the private key is hidden. This is the one I would watch first.
- `aws`, `gcloud` or `az` commands that read their saved profile.
- `terraform plan` against a backend that needs the saved Terraform credentials file.
- `vault` commands that read the saved token.
- `git commit -S` signed commits that need your GnuPG key ring.

Anything that uses an environment variable, HTTPS credentials or the GitHub CLI keeps working, per the docs. If your agent only ever runs tests and linters, you may never see a difference.

## Three gaps worth knowing before you trust the fence

**1. The Read tool is outside the fence.** The docs say so, and give the fix: "To block the Read tool, add a deny rule such as `Read(~/.aws/**)`." If you hid `~/.aws` from shell commands but Claude can still open the file with its Read tool, you protected one door and left another one open. The deny rule is a separate setting in your permissions, not part of the sandbox block.

**2. The unsandboxed retry.** The docs describe an "escape hatch": when a command fails inside the sandbox, Claude can ask to run it again unsandboxed, usually after a failure. Who approves that depends on your mode. A command that fails on a hidden SSH key looks like the kind of failure that prompts such a request, though the docs do not say so. If you approve the retry without reading it, the command runs outside the fence with your keys readable. You can switch the retry off with `"allowUnsandboxedCommands": false` in the sandbox settings, which the docs call strict sandbox mode.

**3. A few ways the hidden list stops applying.** From the docs:

- A location is "readable if you start Claude Code inside it or grant write access to it, such as with `filesystem.allowWrite` or `--add-dir`."
- On Linux and WSL2, setting `CLAUDE_CODE_SUBPROCESS_ENV_SCRUB` turns the list off.
- The list is part of the filesystem layer, so it does not apply if you disable filesystem isolation.
- On Linux and WSL2, "a command can read a location that's created or replaced after the command started."

## Check 1: do you run the sandbox at all, and which version?

Two commands, a minute each. First the version. The docs require 2.1.341 or later:

```bash
claude --version
```

On the machine I write from, this prints `2.1.316 (Claude Code)`. That is older than the release, so the new default does not apply there, and I could not run the sandbox itself to watch it hide anything: this machine also has no `bwrap`, the Linux tool the sandbox relies on. Everything in the sections below that talks about what Claude Code *does* comes from the two pages I read, not from a run of mine. The two scripts are different: I ran both, on a fixture folder, and the output below is real.

Second, find out whether the sandbox is on anywhere on your machine. This looks for the setting in the places Claude Code reads settings from:

```bash
grep -n '"sandbox"' ~/.claude/settings.json .claude/settings.json .claude/settings.local.json 2>/dev/null
```

No output means no file mentions the sandbox. An admin may still have turned it on through managed settings, so if you work in a company with device management, ask. Inside a session, `/sandbox` shows whether the sandbox is on and what its resolved settings are on its Config tab.

## Check 2: which of your logins are in the hidden list?

This script answers "what is at stake." It lists which of the default-hidden locations exist in a home folder. It prints names only. It never opens a file and never prints contents.

```bash {linenos=inline}
#!/usr/bin/env bash
# list-hidden-logins.sh [HOME_DIR]
HOME_DIR="${1:-$HOME}"

echo "== hidden from sandboxed commands by default (per the docs) =="
for p in .aws .config/gcloud .azure .okta .vault-token \
         .terraform.d/credentials.tfrc.json .terraformrc .gnupg; do
  if [ -e "$HOME_DIR/$p" ]; then echo "PRESENT  ~/$p"; else echo "absent   ~/$p"; fi
done

echo
echo "== ~/.ssh: known_hosts, allowed_signers and *.pub stay readable; the rest is hidden =="
if [ -d "$HOME_DIR/.ssh" ]; then
  for f in "$HOME_DIR"/.ssh/* "$HOME_DIR"/.ssh/.[!.]*; do
    [ -e "$f" ] || continue
    b=$(basename "$f")
    case "$b" in known_hosts|allowed_signers|*.pub) echo "readable ~/.ssh/$b"; continue ;; esac
    echo "HIDDEN   ~/.ssh/$b"
  done
else
  echo "absent   ~/.ssh"
fi

echo
echo "== typical files the docs say stay readable (the docs name the tool, not the path) =="
for p in .npmrc .config/gh .git-credentials .docker/config.json .kube; do
  if [ -e "$HOME_DIR/$p" ]; then echo "PRESENT  ~/$p"; else echo "absent   ~/$p"; fi
done

echo
echo "== environment variable NAMES that the hidden-locations list does not cover =="
env | cut -d= -f1 | grep -E '^(AWS_|AZURE_|GOOGLE_|GCLOUD_|VAULT_|TF_TOKEN|GITHUB_TOKEN|GH_TOKEN|NPM_TOKEN|SSH_AUTH_SOCK)' | sort || true
```

I did not run it on my real home folder. I built a fixture home with empty files named like the real ones (a private key, its `.pub`, `known_hosts`, an ssh `config`, a `.aws` folder, a `.npmrc`, a `.vault-token`, a `.config/gh` folder), and ran it with a clean environment that had two variables set. This is the real output:

```text
== hidden from sandboxed commands by default (per the docs) ==
PRESENT  ~/.aws
absent   ~/.config/gcloud
absent   ~/.azure
absent   ~/.okta
PRESENT  ~/.vault-token
absent   ~/.terraform.d/credentials.tfrc.json
absent   ~/.terraformrc
absent   ~/.gnupg

== ~/.ssh: known_hosts, allowed_signers and *.pub stay readable; the rest is hidden ==
HIDDEN   ~/.ssh/config
HIDDEN   ~/.ssh/id_ed25519
readable ~/.ssh/id_ed25519.pub
readable ~/.ssh/known_hosts

== typical files the docs say stay readable (the docs name the tool, not the path) ==
PRESENT  ~/.npmrc
PRESENT  ~/.config/gh
absent   ~/.git-credentials
absent   ~/.docker/config.json
absent   ~/.kube

== environment variable NAMES that the hidden-locations list does not cover ==
AWS_PROFILE
SSH_AUTH_SOCK
```

Two lines in that output are worth a second look. `HIDDEN ~/.ssh/config` is the inference I flagged above: the script follows the docs' exemption list literally. And the last section is there because hiding `~/.aws` does nothing about a variable called `AWS_PROFILE` or a key exported as a variable. I included `SSH_AUTH_SOCK` as a name to look at, not as a claim: the docs do not describe what the sandbox does with agent sockets, so test that one, do not assume it.

Run the script on your real home folder (`bash list-hidden-logins.sh`) and read each `PRESENT` or `HIDDEN` line as a login that some command of yours may depend on.

## The fix: allow one path, not everything

The release notes give two switches. They are not equal.

The narrow one allows a single location back, by its exact path, in your **user** settings:

```json
{
  "sandbox": {
    "filesystem": {
      "allowRead": ["~/.aws"]
    }
  }
}
```

The wide one turns the whole hidden list off:

```json
{
  "sandbox": {
    "credentials": { "preset": "none" }
  }
}
```

If your deploy needs one AWS profile, use the first. The second gives back the SSH keys, the Okta folder, the Vault token and the GnuPG key ring in one line, because one command broke. I would only reach for it if I had decided, on purpose, that the sandbox is there for the network and write limits and not for secrets.

Now the detail that I think will bite teams. The docs say Claude Code honors `preset`, and an `allowRead` entry for one of these locations, "only from user settings, managed settings, and the `--settings` flag." The project's own `.claude/settings.json` is not on that list. So if a team commits the fix to the repository, the line sits in the file and does nothing, on every laptop.

![Five rows. User settings, managed settings and the --settings flag are marked as counting. Project settings and local project settings are marked as not honored.](/img/claude-code-sandbox-hides-ssh-cloud-logins-3.png)

## Check 3: is your fix in a place that counts?

The second script reads settings files you point it at, tells you what each one sets for the sandbox, and warns when a hidden-list setting sits in a kind of file Claude Code ignores for it. It exits with 1 on a warning, so you can put it in a pre-commit hook.

```python {linenos=inline}
#!/usr/bin/env python3
"""sandbox-scope-audit.py label=path [label=path ...]
Labels: user, managed, flag (the --settings flag), project, local."""
import json, pathlib, sys

HONORED = {"user", "managed", "flag"}

def get(d, *keys):
    for k in keys:
        if not isinstance(d, dict) or k not in d:
            return None
        d = d[k]
    return d

def main(args):
    exit_code = 0
    for arg in args:
        label, _, path = arg.partition("=")
        p = pathlib.Path(path).expanduser()
        print(f"[{label}] {path}")
        if not p.exists():
            print("  file not found"); continue
        try:
            data = json.loads(p.read_text())
        except json.JSONDecodeError as e:
            print(f"  not valid JSON: {e}"); exit_code = 1; continue
        preset = get(data, "sandbox", "credentials", "preset")
        allow = get(data, "sandbox", "filesystem", "allowRead")
        print(f"  sandbox.enabled      = {get(data, 'sandbox', 'enabled')}")
        print(f"  credentials.preset   = {preset}")
        print(f"  filesystem.allowRead = {allow}")
        if (preset is not None or allow) and label not in HONORED:
            print("  WARNING: preset / allowRead for hidden locations are not honored from this kind of file")
            exit_code = 1
        elif preset is not None or allow:
            print("  ok: this kind of file is one Claude Code reads these settings from")
    return exit_code

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
```

I ran it on a fixture too: a user settings file that turns the sandbox on, and a project settings file that carries both fixes (`preset: "none"` and `allowRead: ["~/.aws"]`), which is exactly the mistake the docs warn about.

```text
$ python3 sandbox-scope-audit.py user=home/.claude/settings.json \
    project=repo/.claude/settings.json local=repo/.claude/settings.local.json
[user] home/.claude/settings.json
  sandbox.enabled      = True
  credentials.preset   = None
  filesystem.allowRead = None
[project] repo/.claude/settings.json
  sandbox.enabled      = None
  credentials.preset   = none
  filesystem.allowRead = ['~/.aws']
  WARNING: preset / allowRead for hidden locations are not honored from this kind of file
[local] repo/.claude/settings.local.json
  file not found
```

Run on the project file alone, the script's exit status was 1. It only encodes the one rule the docs state, so it is a smoke detector, not a proof. The proof is the probe in the next section.

## A probe for a disposable setup (I did not run this one)

The docs give a test for the sandbox itself: ask Claude to run `touch ~/sandbox-probe`, which should fail with `Operation not permitted` on macOS or `Read-only file system` on Linux and WSL2. They warn that what you type at the `!` prompt usually runs outside the sandbox, so typing a command yourself proves nothing.

For the new default, the same idea works with a decoy file. On a machine that already runs 2.1.341 or later with the sandbox on, and only if you have no real `~/.okta` folder, you can do this:

```bash
mkdir ~/.okta && echo "decoy" > ~/.okta/probe
```

Then ask Claude in a session to run `cat ~/.okta/probe` as a shell command and tell you what happened. Per the docs, the folder is hidden from sandboxed commands, so you should not see the word `decoy`. If Claude asks to retry the command unsandboxed, decline. Then clean up:

```bash
rm -r ~/.okta
```

I am labeling this as untested because I could not run it here. If the result surprises you, treat it as information about your setup, not about my post.

{{< field-note title="Field note" >}}
The first place I would expect this default to bite is a Laravel deploy. Take a small Laravel and Vue app, the kind I build under the Modoo project names. If its deploy is a plain `git push` to a server, or a pull over SSH, it depends on a key in `~/.ssh` and perhaps a host alias in `~/.ssh/config`. I have not run that deploy under the new default, so this is a prediction from the docs, not a result. A coding agent that is allowed to run shell commands will sooner or later try the deploy step, and now it fails in a way that looks like a networking problem. The healthy answer is usually not to open `~/.ssh`. It is to ask who should be running the deploy: an agent that can also edit the code and run arbitrary commands, or you, in a separate terminal, after you read the diff. The new default makes that conversation happen. I would rather have it happen on purpose than on a Thursday afternoon.
{{< /field-note >}}

## What this post is not saying

- It is not saying the sandbox is unsafe. The change tightens a default, and I think that is the right direction.
- It is not saying your keys are exposed today. They are exposed only if the paths in the "still readable" column hold something sensitive and an agent you do not trust reaches them.
- It is not a test of the sandbox. I did not run Claude Code's sandbox, because the copy on this machine is older than the release and the Linux dependency is not installed. The two scripts ran on fixtures, not on a real home folder.
- It is not advice to switch to a different coding agent, and it does not cover how other agents treat these folders.
- It is not a claim about Claude Desktop beyond the two notes above. The docs add that which Desktop sessions hide these locations "can change," so the safe move there is to configure each location you need hidden or readable.

## What you should do Monday morning

1. **Find out if the sandbox is on.** Run `claude --version` and the `grep` from Check 1. Write down the version and whether any file turns the sandbox on. If an admin manages your machine, ask them.
2. **Run `list-hidden-logins.sh` on your real home folder.** Read each `PRESENT` and `HIDDEN` line as "which of my jobs depends on this?" Write the answer next to it.
3. **Pick one command that matters** (the deploy, the cloud CLI call, the signed commit) and decide who runs it: you in a terminal, or the agent. Only the second case needs an allow rule.
4. **Allow one path, in user settings.** Use `sandbox.filesystem.allowRead` with the exact path. Do not reach for `preset: "none"` because one command broke.
5. **Run `sandbox-scope-audit.py`** on your user, project and local settings files. Move any hidden-list setting you find in a project file into user settings, or ask your admin to put it in managed settings.
6. **Close the Read tool gap.** Add a deny rule for each login folder you do not want the agent to open, in the shape the docs show: `Read(~/.aws/**)`. Test it once.
7. **Decide about the retry.** If you approve unsandboxed retries without reading them, the fence is decoration. Either read each one, or set `"allowUnsandboxedCommands": false` and accept the failures.
8. **Run the decoy probe** from the section above on a throwaway setup, and keep the result with the date.

If you like checks of this size, [AGENTS.md vs CLAUDE.md: Which One Does Claude Code Read?](/blog/agents-md-is-not-the-project-instructions/) covers how coding agents load project rules, [how to check your Antigravity quota](/blog/antigravity-custom-agents-quota-one-task-check/) uses the same "read the source, then measure one real task" shape, [claude -p exit code 0 with no work done](/blog/claude-p-exit-0-skipped-step/) covers silent CLI skips, and [an allowed-tools rule left behind after plan mode](/blog/leftover-allowed-tools-is-not-plan-mode-stuck/) is another case where the setting you think you have is not the setting that runs. The [AI agent operations hub](/ai-agent-operations/), the [developer tools notes](/developer-tools/) and [start here](/start-here/) collect the rest.

## Further reading

{{< source href="https://github.com/anthropics/claude-code/releases/tag/v2.1.341" label="Claude Code v2.1.341 release notes (Dec 9, 2026)" >}}

{{< source href="https://code.claude.com/docs/en/sandboxing" label="Claude Code docs: Configure the sandboxed Bash tool, including Credentials hidden by default" >}}

{{< source href="https://code.claude.com/docs/en/settings-reference" label="Claude Code docs: settings reference (sandbox.filesystem.allowRead, sandbox.credentials.preset)" >}}
