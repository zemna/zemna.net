---
title: "AGENTS.md vs CLAUDE.md: Which One Does Claude Code Read?"
date: 2026-09-20T07:00:00+07:00
lastmod: 2026-12-29T13:00:00+07:00
draft: false
slug: "agents-md-is-not-the-project-instructions"
description: "Claude Code reads AGENTS.md only when there is no CLAUDE.md. See the exact rules, how to load both files, and how to keep one file for every AI tool."
answer: "Claude Code reads `CLAUDE.md` first. It reads `AGENTS.md` only when there is no `CLAUDE.md`, `.claude/CLAUDE.md` or `CLAUDE.local.md` in your working folder or above it, and only from version 2.1.277. To use both, put the line `@AGENTS.md` at the top of your `CLAUDE.md`, or set Project instructions to `claude-md-and-agents-md` in `/config`."
topics: ["ai-agents"]
tags: ["claude-code", "agents-md", "claude-md", "project-instructions", "coding-agents"]
cover: /covers/agents-md-is-not-the-project-instructions.png
seo:
  primaryQuery: "agents.md vs claude.md"
  secondaryQueries:
    - "does claude code read agents.md"
    - "claude code agents.md not loading"
    - "claude.md import agents.md"
---

Both files do the same job. They tell an AI coding tool how your project works: how to run the tests, which folders to leave alone, how you name things.

`AGENTS.md` is the shared name. Codex, Cursor, Gemini CLI, GitHub Copilot's coding agent and many others support it. `CLAUDE.md` is the name Claude Code started with. The trouble begins when a project has both, because Claude Code then reads only one of them by default.

<!--more-->

## Which file does Claude Code read?

This is the rule from the official docs, which I checked again on December 29, 2026:

| Your project has | Claude Code reads |
|---|---|
| Only `AGENTS.md` | `AGENTS.md` |
| Only `CLAUDE.md` | `CLAUDE.md` |
| Both | `CLAUDE.md` only |
| `CLAUDE.md` with the line `@AGENTS.md` in it | Both |

[Source: https://code.claude.com/docs/en/memory]

"Has" means in the folder where you start Claude Code, or in any folder above it. So a `CLAUDE.md` two levels up also counts.

## Why is Claude Code ignoring my AGENTS.md?

Go through this list from the top:

1. **There is a `CLAUDE.md` somewhere.** Look in the project folder, in `.claude/`, and in the folders above.
2. **You have a `CLAUDE.local.md`.** This one surprises people. It is a private file that Git ignores, so your teammates do not have it. It still counts, and it switches `AGENTS.md` off for you alone.
3. **Your version is old.** Reading `AGENTS.md` directly needs Claude Code 2.1.277 or later. Check with `claude --version`.
4. **You just upgraded.** In some cases the first session after the upgrade still reads only `CLAUDE.md`. Start a new session.
5. **You use Amazon Bedrock or turned telemetry off,** and your version is older than 2.1.281. Update.
6. **The file has another name.** `AGENTS.local.md`, `AGENTS.override.md` and anything inside `.agents/` are not read.

Two files do not get in the way: your personal `~/.claude/CLAUDE.md`, and the rules in `.claude/rules/`. They load together with `AGENTS.md`.

This command shows every file that can switch it off:

```bash
d="$PWD"
while :; do
  for f in CLAUDE.md .claude/CLAUDE.md CLAUDE.local.md; do
    [ -f "$d/$f" ] && [ "$d" != "$HOME" -o "$f" != ".claude/CLAUDE.md" ] && echo "$d/$f"
  done
  [ "$d" = "/" ] && break
  d=$(dirname "$d")
done
```

If it prints nothing, no `CLAUDE.md` is blocking your `AGENTS.md`.

## How do you make Claude Code read both files?

There are two ways.

**The import.** Put this in `CLAUDE.md`:

```markdown
@AGENTS.md

## Only for Claude Code

- Use plan mode before you change a database migration.
```

Everyone who clones the project gets it, and it works on old versions too. This is the one I would choose for a team.

**The setting.** Type `/config` in Claude Code and change **Project instructions**:

| Value | What it reads |
|---|---|
| `claude-md-or-agents-md` | `CLAUDE.md`, or `AGENTS.md` if there is none. This is the default |
| `claude-md-and-agents-md` | Both |
| `claude-md` | `CLAUDE.md` only |
| `managed-only` | At launch, only your organization's managed file and auto memory |

The setting lives on your own machine. Claude Code ignores it in a project's settings file, so you cannot commit it to fix the problem for the whole team. [Source: https://code.claude.com/docs/en/memory]

## Should you use AGENTS.md or CLAUDE.md?

| Your team uses | Do this |
|---|---|
| Only Claude Code | Keep `CLAUDE.md`. Nothing to change |
| Claude Code and other tools | Put the rules in `AGENTS.md`, and a `CLAUDE.md` that starts with `@AGENTS.md` |
| Only other tools, and you try Claude Code | Keep `AGENTS.md`. Do not add a `CLAUDE.md` |

What you should avoid is two full files with the same rules. One gets updated, the other does not, and two tools then follow different rules in the same project.

Watch out for `/init` too. It creates a `CLAUDE.md`, and from that moment your `AGENTS.md` is no longer read by default.

## What should you write in the file?

Short facts that a new teammate would also need:

```markdown
# Project rules

- Run tests with `php artisan test`. All tests must pass before you finish.
- Vue components live in `resources/js/Components`.
- Never edit files in `database/migrations` that are already on main.
- Ask before you add a new package.
```

Leave out anything the tool can read from the code. A rule that really must hold, such as "never push to main", belongs in a branch rule or a CI check. Instructions guide a model, but they do not stop it.

{{< field-note title="Field note" >}}
The confusing case is the one where only one person has the problem. Everyone shares the same `AGENTS.md`, and for one developer the agent keeps skipping the test command. The cause is often a private `CLAUDE.local.md` with nothing but a sandbox address in it. Nobody sees it in review, because Git ignores the file.
{{< /field-note >}}

## What you should do Monday morning

1. Run the command above in your main project.
2. If both files exist, move the shared rules to `AGENTS.md` and reduce `CLAUDE.md` to `@AGENTS.md` plus the lines only Claude needs.
3. Ask each teammate whether they have a `CLAUDE.local.md`.
4. Start a new session and ask: "Which command runs the tests here, and which file told you?" The answer shows what was loaded.

## Further reading

- [Claude Code docs: AGENTS.md](https://code.claude.com/docs/en/memory#agents-md)
- [The AGENTS.md format](https://agents.md)
- [Your coding agent needs a map, not a bigger context window](/blog/your-coding-agent-needs-a-map-not-a-bigger-context-window/)
- [A Claude Code job can exit 0 and still skip the step](/blog/claude-p-exit-0-skipped-step/)
