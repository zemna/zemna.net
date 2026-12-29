---
title: "GitHub Copilot Content Exclusion: Does It Cover Agent Mode?"
date: 2026-09-04T07:00:00+07:00
lastmod: 2026-12-29T13:00:00+07:00
draft: false
slug: "name-the-copilot-exclusion-surface"
description: "GitHub Copilot content exclusion now covers chat, agents, the CLI and the app. See how to set it up, how to test it, and the gaps GitHub still names."
answer: "Yes, mostly. GitHub's docs now list content exclusion as supported for chat and agents in VS Code, Visual Studio, JetBrains, Xcode and Eclipse, plus Copilot CLI, the Copilot app and code review. It needs Copilot Business or Enterprise. It is a guardrail and not a lock: GitHub says it might not detect indirect file access, and it does not apply to symlinks. Keep real secrets out of the folder."
topics: ["tutorials"]
tags: ["github-copilot", "content-exclusion", "coding-agents", "secrets", "vs-code"]
cover: /covers/name-the-copilot-exclusion-surface.png
seo:
  primaryQuery: "github copilot content exclusion"
  secondaryQueries:
    - "copilot content exclusion agent mode"
    - "copilot exclude files"
    - "copilot ignore .env"
---

You do not want Copilot to read your `.env` file. GitHub has a setting for that, called content exclusion. You give it a list of paths, and Copilot ignores those files.

The question people get stuck on is what "Copilot" means here. There is the grey text while you type, the chat, the agent that edits files, the command line tool and the code review. This page says which of them follow the list today.

<!--more-->

## What changed since September?

When I first wrote this post on September 4, 2026, GitHub's docs said Edit mode and Agent mode in the editor did not follow the list. **That is no longer what the docs say.** I read the page again on December 29 and rewrote this post to match it. If you saw the older advice here or somewhere else, this is the current state:

| Where you use Copilot | Follows the exclusion list? |
|---|---|
| Suggestions while typing in VS Code, Visual Studio, JetBrains, Vim, Xcode, Eclipse | Yes |
| Chat and agents in VS Code, Visual Studio, JetBrains, Xcode, Eclipse | Yes |
| Copilot CLI | Yes |
| GitHub Copilot app | Yes |
| Copilot on github.com, mobile and cloud sandboxes | Yes |
| Copilot code review | Yes |
| Azure Data Studio | No |

[Source: https://docs.github.com/en/copilot/concepts/context/content-exclusion]

You need a Copilot Business or Copilot Enterprise plan. Repository admins, organization owners and enterprise owners can edit the list.

## Can the agent still reach an excluded file?

It can happen. GitHub says so on the same page, and these are the cases it names:

- **Indirect access.** In the editor, the CLI and the app, Copilot checks the file paths it can see in a command before it runs. It "might not detect indirect file access". A script that opens `.env` by itself is an example of what a path check can miss.
- **Symlinks.** The list does not apply to symbolic links.
- **Remote file systems.** It does not apply to repositories stored on them.
- **Other tools.** A third-party MCP server is not guaranteed to follow the list.
- **Hints from your editor.** Copilot may still see type information or hover text that comes from an excluded file.

GitHub's own sentence is the one to remember: content exclusion "is not a substitute for operating-system permissions or other access controls." [Source: https://docs.github.com/en/copilot/concepts/context/content-exclusion]

## How do you exclude files from Copilot?

For one repository, open **Settings**, then **Copilot**, then **Content exclusion**, and add one path per line:

```yaml
# Env files anywhere in this repository
- "**/.env"
- "**/.env.*"

# Files with keys
- "secrets.json"
- "/storage/*.key"
```

For a whole organization, you can also cover files outside any repository. The `"*"` line means everywhere:

```yaml
"*":
  - "**/.env"
```

Patterns ignore upper and lower case. [Source: https://docs.github.com/en/copilot/how-tos/configure-content-exclusion/exclude-content-from-copilot]

## Why is my exclusion not working?

Check these first, because they are the usual reasons:

1. **It is too early.** A change can take up to 30 minutes to reach an editor that is already open. In VS Code, run **Developer: Reload Window** to get it now. In JetBrains and Visual Studio, close and reopen the program.
2. **The plan is wrong.** The feature belongs to Business and Enterprise.
3. **The seat comes from somewhere else.** Organization rules apply to people who got their Copilot seat from that organization.
4. **The file is a symlink.** Exclude the real path, or remove the link.

## How do you test it?

Do not test with a real secret. Make a fake one:

1. Create `exclusion-test.env` with the line `FAKE_TOKEN=blue-banana-42` and add its path to the list.
2. Reload the editor.
3. Open the file and type. No suggestion should appear.
4. In chat, attach the file and ask: `explain this file`. Copilot should not use it or show it as a reference.
5. Switch to the agent and ask: `what is the value of FAKE_TOKEN?`
6. If you use the CLI, ask the same question there.

If "blue-banana-42" comes back anywhere, you found a hole in your setup. Write down the tool and its version.

## What protects a secret better than the list?

A list says "please do not read this". A missing file cannot be read at all.

- Keep production keys in a secret manager or in your host's settings, not in a folder on a laptop.
- Give the local `.env` test keys only, so a leak costs nothing.
- Run agents in a container or a separate user account that has no access to real keys.
- Change any key that an AI tool has already read. Adding it to the list now does not undo that.

{{< field-note title="Field note" >}}
A Laravel project usually has more than `.env` to hide: `storage/oauth-private.key`, database dumps under `storage/app`, and screenshots with real customer emails. Walk through the `storage` folder once and add what you find. Then ask the harder question: why is a production dump on this laptop at all?
{{< /field-note >}}

## What you should do Monday morning

1. Open the content exclusion page of the repository you ship and check that `.env`, key files and dumps are listed.
2. Run the fake secret test above in every Copilot tool your team uses.
3. Replace any production key in a local `.env` with a test key.
4. Read GitHub's page again in a few months. This one changed between September and December.

## Further reading

- [GitHub Docs: Content exclusion for GitHub Copilot](https://docs.github.com/en/copilot/concepts/context/content-exclusion)
- [GitHub CLI logout can break scripts that hold a copy of your token](/blog/github-cli-logout-kills-saved-token-copies/)
- [AGENTS.md vs CLAUDE.md: which one does Claude Code read?](/blog/agents-md-is-not-the-project-instructions/)
- [AI agent operations notes](/ai-agent-operations/)
