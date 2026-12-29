---
title: "How to Check Your Antigravity Quota and Reset Time"
date: 2026-11-30T07:00:00+07:00
lastmod: 2026-12-29T13:45:00+07:00
draft: false
slug: "antigravity-custom-agents-quota-one-task-check"
description: "Check your Antigravity quota in the CLI, app or editor, see when it resets, and learn why it can run out early. Includes the custom agent 4x story."
answer: "In Antigravity CLI, type `/usage` in a session or run `agy usage` in your shell. In the desktop app, open Settings > Usage. Both show how much is left and when it resets. Free and Google AI Plus accounts have a weekly limit. Paid Pro and Ultra plans refresh every 5 hours, up to a weekly limit."
topics: ["developer-tools"]
tags: ["antigravity-cli", "google-antigravity", "gemini", "custom-agents", "quota", "usage-limits", "coding-agents", "cost-control"]
cover: /covers/antigravity-custom-agents-quota-one-task-check.png
seo:
  primaryQuery: "how to check antigravity quota"
  secondaryQueries:
    - "antigravity quota reset time"
    - "antigravity cli usage command"
    - "antigravity custom agent 4x quota"
---

Antigravity stops in the middle of a task and says the quota is reached. You want to know two things: how much is left, and when it comes back.

This page shows where to look on each version of Antigravity, how the two limits work, and what makes them run out early.

<!--more-->

{{< note title="Updated on December 29, 2026" >}}
This post first reported that custom agents used about 4 times the normal quota. **Google reverted that change on November 30**, a few hours after I published. I rewrote the post around the question most people have, and the custom agent story is now one section below.
{{< /note >}}

## Where do you check your Antigravity quota?

| Where you work | How to check |
|---|---|
| Antigravity CLI, inside a session | Type `/usage` (or `/quota`) |
| Antigravity CLI, from your shell | Run `agy usage` |
| Desktop app | Open **Settings > Usage** |
| Antigravity on the web | Open **Settings > Usage** |
| VS Code, Visual Studio, Eclipse | Open **Model selector > View Usage** in the chat panel |
| JetBrains, Android Studio, Zed, Xcode | Type `/usage` in the chat panel |
| Phone app | Open **Settings > Usage** |

[Source: https://antigravity.google/docs/plans]

`agy usage` prints one row for each limit: the model group, how much is left and when it resets. For a script, ask for JSON:

```bash
agy usage --json
```

Two cases are different. If you sign in with a Gemini API key, `agy usage` is not available, and you check the key in Google AI Studio instead. On Gemini Enterprise and Google Cloud accounts, the quota bars are hidden by default, so ask your admin.

## How do you keep the quota on screen?

The CLI can show it all the time in the status line. It is off by default. Type `/config`, open **Usage Indicators**, and tick **Model quota** and **Quota reset time** with the space bar. Press Enter to save.

You can also write it in `~/.gemini/antigravity-cli/settings.json`:

```json
{
  "usageIndicators": ["context", "quota", "reset"]
}
```

The line then shows something like `82%(3h)`: 82% left, and 3 hours until the reset. [Source: https://antigravity.google/docs/cli/statusline]

## When does the Antigravity quota reset?

It depends on your plan. This is what Google's plans page said on December 29, 2026:

| Plan | When it refreshes |
|---|---|
| Free and Google AI Plus | Weekly limit |
| Google AI Pro (paid) | Every 5 hours, up to a weekly limit |
| Google AI Ultra | Every 5 hours, with the highest 5-hour and weekly limits |

So on a paid plan you have **two limits at the same time**. If the 5-hour one is empty, you wait a few hours. If the weekly one is empty, the next 5-hour refresh does not help you. Look at both rows in `/usage` before you decide to wait.

The models in a group share the same limits. Using one Gemini model also takes from the others in the Gemini group.

Google does not give a fixed number of prompts. It says the limits follow how much work the agent does for each prompt, and that they can change with capacity. [Source: https://antigravity.google/docs/plans]

## Why does the quota run out so fast?

Google's page names the main reason: parallel and long-running commands make more model calls than one chat turn. Its advice, in plain words:

1. **Check before a big run.** Look at `/usage` before you start `/swarm` or `/goal`.
2. **Use a lighter model for simple work.** Let the strong model plan, and give searching and small edits to Gemini Helium or Gemini Hydrogen.
3. **Say where to stop.** `/goal` has no limit on the number of rounds. Name the files and the test command, so the agent knows when it is done.
4. **Know what happens at zero.** A `/swarm` worker that hits the limit pauses. It does not start again by itself when the quota comes back.

On paid Pro and Ultra plans you can also turn on AI credits, which are used only after the normal quota is empty. Run `/credits` to see the balance. That is extra money, so check the setting if you do not want it.

## Do custom agents still use 4 times the quota?

**No, Google says it reverted that.** Here is what happened, because old posts about it are still around:

- **November 26:** a user opened [issue #1890](https://github.com/google-antigravity/antigravity-cli/issues/1890). In their test, a custom agent used 4 times more quota per token on version 1.5.17 than on 1.5.16. The default agent did not change.
- **November 27:** a project collaborator answered that it was "intentional, not a regression".
- **November 30:** the same collaborator wrote: "We have reverted this change, no update required on your end." They said the change was made to fight abuse.
- **December 17:** another user repeated the test on version 1.5.32 and measured the same rate for a custom agent and the default agent.

I did not run these tests. The numbers belong to the people in that thread. The collaborator also said they will look for other ways to stop abuse, so the rate could change again.

## How do you test what one task costs?

If your quota drops faster than you expect, measure one real task. You do not need a special tool:

1. Close other Antigravity sessions, so nothing else uses the quota.
2. Run `agy usage --json > before.json`.
3. Run one normal task, such as a review of two files.
4. Wait a minute, then run `agy usage --json > after.json`.
5. Compare the two files.

Do it twice for each setup you want to compare, for example with and without `--agent`. The model does not think the same amount every time, so one run can mislead you. The reading can also be a little late, which is why step 4 waits.

{{< field-note title="Field note" >}}
Write the result down with the date and the `agy` version. The rate in this story changed twice in one week, and a number without a version is hard to use later. A small text file in the repo is enough.
{{< /field-note >}}

## Quick answers

**Is `/quota` different from `/usage`?** No. In the CLI it is another name for the same command. In editors such as JetBrains and Zed, only `/usage` works.

**Does checking the quota use quota?** In JetBrains, Android Studio, Zed and Xcode, Google says `/usage` runs without a model turn. `agy usage` also works without starting a session.

**Can I reset the quota myself?** I found no reset button in Google's docs. The documented options are to wait, switch to a model from another group, use AI credits on a paid plan, or upgrade.

## What you should do Monday morning

1. Run `agy usage`, or open **Settings > Usage**, and look at both limits.
2. Turn on **Model quota** and **Quota reset time** in `/config`.
3. Before your next big `/swarm` or `/goal` run, check the numbers first and pick a lighter model for the simple parts.

More checks like this are in the [developer tools notes](/developer-tools/) and the [AI agent operations hub](/ai-agent-operations/).

## Sources

{{< source href="https://antigravity.google/docs/plans" label="Plans and AI credits (Google Antigravity docs)" >}}

{{< source href="https://antigravity.google/docs/cli/commands/usage" label="Model quotas, the /usage command (Google Antigravity docs)" >}}

{{< source href="https://antigravity.google/docs/cli/statusline" label="Status line and usage indicators (Google Antigravity docs)" >}}

{{< source href="https://github.com/google-antigravity/antigravity-cli/issues/1890#issuecomment-7270213103" label="The comment that says the custom agent change was reverted (GitHub)" >}}
