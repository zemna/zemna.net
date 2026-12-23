---
title: "npm create cloudflare Now Fails on Purpose. Seven of the Nine Cloudflare Guides I Opened Still Tell You to Run It"
date: 2026-12-23T07:00:00+07:00
draft: false
slug: "npm-create-cloudflare-retired-guides-still-run-it"
description: "Cloudflare retired create-cloudflare on Dec 22: it now exits 1 and creates nothing. I ran seven commands, read nine framework guides, and tried cf init and cf migrate in empty folders."
topics: ["developer-tools"]
tags: ["cloudflare", "create-cloudflare", "wrangler", "cf-cli", "npm", "scaffolding", "onboarding", "ci"]
cover: /covers/npm-create-cloudflare-retired-guides-still-run-it.png
seo:
  primaryQuery: "npm create cloudflare retired cf init"
  secondaryQueries:
    - "create-cloudflare has been retired exit code 1"
    - "wrangler init now shows setup instructions cf init"
    - "cf migrate wrangler.jsonc cloudflare.config.ts git worktree not clean"
---

Somewhere in your team there is a line that says `npm create cloudflare@latest`. It sits in a README, an onboarding note, a CI script, or a tutorial you wrote last spring. Since yesterday evening, Jakarta time, that line prints a notice and exits with code 1. It creates nothing.

That part is Cloudflare's decision and it is stated plainly in the release notes. The part that surprised me is what happens next. The notice tells you to read the framework guides. I opened nine of those guides this morning, and seven of them still tell you to run the command that just failed. The question is not whether Cloudflare's new tool works; it is whether the commands written down in your repository and in the guides you copy from still do what they say.

I ran every command in empty folders. Seven results are in the table below, and the files each one created (or did not) are listed after it.

<!--more-->

{{< note type="note" title="Written Dec 23 at about 08:00 Jakarta time" >}}
Everything Cloudflare says comes from pages and release notes I opened this morning. Everything marked "I ran" happened in empty folders on a server of mine, with no Cloudflare login and nothing deployed. Cloudflare edits its guides often. If you read this later, open the pages yourself and trust them over my table.
{{< /note >}}

## What changed, in plain words

`create-cloudflare` is a small program that npm runs when you type `npm create cloudflare`. For years it asked a few questions and then built a starter project for you: a folder, a `wrangler.jsonc` config file, a first Worker, a test. People call that kind of tool a scaffolder, because it puts up the frame of a project.

On Dec 22, version 3.0.0 reached npm as the `latest` version at 14:28 UTC, which is 21:28 in Jakarta. The GitHub release followed about 15 minutes later. Its release note says:

> Retire the Create Cloudflare scaffolding CLI
>
> The `create-cloudflare` executable now prints a migration notice and exits without creating a project. Use `cf init my-worker` to create a standalone Worker, or follow the Workers framework guides for framework-based apps.
>
> To import a deployed Worker, run `cf init --from-worker <worker>`.

`cf` is Cloudflare's newer command line tool. Its changelog entry of Dec 8 says: "`cf` is the recommended default CLI for all Cloudflare projects, both new and existing." So this is a planned handover. Nothing here is a bug. The old tool is switched off and the new one takes its place.

The same release batch changed Wrangler, the older command line tool many projects already use. Wrangler 4.177.0 says: for new projects, `wrangler init` "now shows setup instructions instead of scaffolding a project." Existing projects that only run `wrangler deploy` or `wrangler dev` are not mentioned in either release note, and I did not run those two commands.

## Seven commands, seven results

Each row is one command in a fresh empty folder. "Created" means a project folder with a `package.json` appeared.

| # | Command | Exit | Created |
|---|---|---|---|
| 1 | `npm create cloudflare@3.0.0 my-worker` | 1 | nothing |
| 2 | The Vue guide's own line: `npm create cloudflare@latest -- my-vue-app --framework=vue` | 1 | nothing |
| 3 | The TanStack Start guide's own line: `npm create cloudflare@latest -- my-tanstack-start-app --framework=tanstack-start` | 1 | nothing |
| 4 | `npx wrangler@4.177.0 init my-worker` | 1 | nothing |
| 5 | `npx wrangler@4.176.2 init my-worker -y` (a release from before the change) | 1 | nothing |
| 6 | `npm create cloudflare@2 my-worker -- --type=hello-world --lang=ts --no-git --no-deploy --no-open` | 0 | project with `wrangler.jsonc` |
| 7 | `npx cf@1.3.0 init my-worker --no-install --package-manager npm` | 0 | project with `cloudflare.config.ts` |

![Seven commands, their exit codes and what each created](/img/npm-create-cloudflare-retired-guides-still-run-it-1.png)

Row 1 also failed when I added the CI-style flags `--type=hello-world --lang=ts --no-git --no-deploy --no-open`: same exit 1, same empty folder. The flags do not change anything because the program stops before it reads them.

The failure is loud. The message on standard error is:

```text
Create Cloudflare has been retired.
To create a standalone Worker, run `cf init my-worker`.
Get started: https://developers.cloudflare.com/cf/get-started/first-worker/
For framework-based apps, see https://developers.cloudflare.com/workers/framework-guides/
```

That is the good news. A job that runs this command stops at that step. It does not carry on with an empty folder. If you have read my post about a [nightly Claude Code job that exits 0 and skips the step](/blog/claude-p-exit-0-skipped-step/), this is the opposite case: a tool that tells the truth with its exit code. The risk here is not a silent skip. The risk is the day a new teammate follows your README and the first command fails.

## The notice sends you to pages that run the dead command

Read the last line of that message again. "For framework-based apps, see" the framework guides. So a person who runs the Vue line from the Vue guide gets told to go to the framework guides, where the Vue guide shows the same line.

![A loop: you run the command, the notice sends you to the guides, the guide shows the command](/img/npm-create-cloudflare-retired-guides-still-run-it-2.png)

To see how widespread that is, I tried 19 guide addresses under `/workers/framework-guides/web-apps/` by their likely names. Nine returned a page and ten returned "not found", so this is not a count of all Cloudflare guides. I downloaded the raw Markdown of the nine and counted lines that mention `create cloudflare` or `create-cloudflare`, and lines that mention `cf init`.

| Guide | Lines with `create cloudflare` | Lines with `cf init` | Page last modified |
|---|---|---|---|
| Vue | 5 | 0 | 2026-04-23 |
| Svelte | 3 | 0 | 2026-11-05 |
| TanStack Start | 3 | 0 | 2026-11-05 |
| Next.js | 4 | 0 | 2026-11-05 |
| SvelteKit | 5 | 0 | 2026-11-05 |
| React Router | 7 | 0 | 2026-11-12 |
| Astro | 7 | 0 | 2026-11-30 |
| Remix | 0 | 1 | 2026-12-09 |
| React | 0 | 2 | 2026-12-18 |

The split follows the edit date. Of these nine, every guide last edited before Dec 8, the day `cf` 1.0 became generally available, still shows the old command. The two guides edited after that date show `cf init`. I ran two of the old lines exactly as printed (rows 2 and 3 above) and both failed.

![Nine guides split by last edit date: seven before Dec 8 show the old command, two after show cf init](/img/npm-create-cloudflare-retired-guides-still-run-it-3.png)

I do not read this as carelessness. A docs team that rewrites guides one by one will always have a few days where some pages are new and some are old. It is a normal gap. It matters because the person who gets stuck is a beginner, and the notice they see sends them back to the page they came from. If you teach Cloudflare to new people, expect that question this week.

## A pinned Wrangler still ran the unpinned scaffolder

Row 5 is the one I would have guessed wrong. Wrangler 4.176.2 is a release from before the change. A lockfile that pins it looks safe. I ran `init` and the first thing it printed was:

```text
Running `npm create cloudflare my-worker -y -- --wrangler-defaults`...
```

There is no version after `cloudflare` in that line. Wrangler starts the scaffolder through npm without a pin, npm fetches whatever is `latest`, and `latest` is now the retired 3.0.0. The result was the same retirement notice, followed by Wrangler's own "failed with exit code 1" error.

Wrangler 4.177.0 handles it by stopping early and printing the `cf init` advice. Its release note adds one exception: `wrangler init --from-dash <worker>` keeps working because "Wrangler runs `create-cloudflare@^2` for this command." Cloudflare itself pins to major version 2 for the one path it keeps alive. I did not run `--from-dash`, because it needs a login.

The lesson is general. Pinning a tool in a lockfile pins that tool. It does not pin the tools that tool starts later. When a command is a thin wrapper around `npm create something`, the real version is whatever npm serves that minute.

## What works today: two routes

**Route A: stay on the old scaffolder.** `npm create cloudflare@2` still works. The newest 2.x on npm is 2.76.4, published Dec 21, and it built a project (row 6). The result is the familiar layout: `wrangler.jsonc`, `src/index.ts`, a `test` folder, `vitest.config.mts`, and scripts that call `wrangler dev` and `wrangler deploy`. Its last prompt asked whether to add an `AGENTS.md` file, and the run still ended with exit 0 in CI mode. I did not check whether Cloudflare will keep publishing 2.x. The Wrangler note pins to it for now, which is a sign, not a promise.

**Route B: move to `cf init`.** Row 7 created this tree (without `node_modules`, because I passed `--no-install`):

```text
my-worker/
  cloudflare.config.ts
  package.json
  tsconfig.json
  vite.config.ts
  vitest.config.ts
  src/index.ts
  test/index.test.ts
  .gitignore
```

The config file is TypeScript now, not JSON:

```ts
import { bindings, defineConfig } from "cf/config";
import * as entrypoint from "./src/index.ts" with { type: "cf-worker" };

export default defineConfig({
	worker: {
		name: "my-worker",
		compatibilityDate: "2026-12-17",
		entrypoint,
		observability: {
			enabled: true,
			logs: { enabled: true },
			traces: { enabled: true, headSamplingRate: 0.05 },
			issues: { enabled: true },
		},
		env: {
			WORLD: bindings.text("World"),
		},
	},
});
```

Three things in the generated project are worth reading before you commit it:

- **Logs, issues and traces are on.** `cf init` printed this line: "cloudflare.config.ts enables logs, Issues and traces (5% sampling). Usage may incur charges." The `wrangler.jsonc` from route A also has `observability` switched on, so the setting itself is not new. The new tool prints the charge warning. I did not look for the same warning in the older tool's output.
- **The toolchain changed with it.** `package.json` lists `vite-plus`, `typescript` at `^7.0.2`, and `vitest` at `5.1.2`, and its `engines` field asks for Node `^22.19.0 || ^24.11.0 || >=26.0.0`. My server runs Node 26.12.1. A CI image on Node 20 would need an upgrade before this project installs cleanly. The docs say `cf` supports the latest Node LTS releases and the latest active release.
- **The scripts call `cf`.** `dev`, `build` and `deploy` run `cf dev`, `cf build` and `cf deploy`. I did not run any of them, because they need a login for deploy and I wanted no real account involved.

## An existing project: cf migrate on a toy

If you already have a `wrangler.jsonc`, the retirement does not force anything today. `cf migrate` is the tool for people who want to move anyway. I made a toy project with a `vars` entry, a KV binding and a `staging` environment, committed it, and ran the preview first:

```bash
npx cf@1.3.0 migrate --dry-run   # exit 0, "Would update 3 file(s)"
npx cf@1.3.0 migrate             # exit 0, "Updated 3 file(s)"
```

The three files were `cloudflare.config.ts`, `package.json` and `package-lock.json`. The `vars` entry became `bindings.text("hello")`, the KV namespace became a `bindings.kv` entry with the same id, and the `staging` environment became a `switch (ctx.mode)` branch that you select with the `--mode` flag. The tool listed that last change as a follow-up item.

Three observations from my runs, on two toy projects:

1. **`wrangler.jsonc` stayed in the folder.** After the migration the project had two config files, and the `deploy` script in `package.json` still said `wrangler deploy`. Which one a real deploy reads, I did not test. Cloudflare's migration page offers "continue using Wrangler" as an alternative to migrating, so both routes are open. A repository with two live config files needs a written rule about which one wins.
2. **The clean-tree rule is real.** I edited a file without committing and ran the real command. It exited 1 with `Git worktree is not clean. Commit or stash your changes first, or rerun with --force to bypass this safety check.` The `--dry-run` form ran fine on the same dirty tree, which matches the docs: the dry run does not check the worktree.
3. **A second run refuses to overwrite.** I ran the preview again after the first migration. It exited 1 with `Cannot migrate because ... cloudflare.config.ts already exists`. That is the safe behaviour. It also means a half-finished migration needs a person, not a retry.

{{< field-note title="Field note" >}}
In a Laravel and Vue repository, Cloudflare is usually a small part of the picture: a Worker for a webhook, a static docs site, a cache rule. That is exactly why this change hides well. Nobody owns the "how do we create a new Worker" step. It lives in a README written once and in someone's shell history. I searched every text file in the three project folders on this server for `create cloudflare` and `wrangler init` and found nothing. This site deploys through Cloudflare Pages from a git push, so the command is not in my path. For a team with a handful of Workers, I would add one line to the repository's contributing notes: which command creates a Worker today, and which version of Node it needs. The [Laravel and Vue SaaS page](/laravel-vue-saas/) has the longer version of how I keep such notes next to the code.
{{< /field-note >}}

## A smoke test that fails when the project does not appear

Exit codes tell you part of the story. The other part is "did the thing I expected exist afterwards?" A scaffold command that exits 0 and leaves an empty folder is the dangerous kind, and a future version of any scaffolder can do exactly that. This 20-line script runs a command in a fresh folder and checks both:

{{< details summary="scaffold-smoke.sh (read it before you run it)" >}}

```bash
#!/usr/bin/env bash
# usage: scaffold-smoke.sh <expected-file> -- <command> [args...]
set -u
expected="$1"; shift
[ "${1:-}" = "--" ] && shift
tmp="$(mktemp -d)"
cd "$tmp" || exit 2
"$@" > "$tmp/.out" 2> "$tmp/.err"
code=$?
if [ "$code" -ne 0 ]; then
  echo "SCAFFOLD FAIL: exit $code (first stderr line: $(head -n 1 "$tmp/.err"))"
  exit 1
fi
if [ ! -e "$expected" ]; then
  echo "SCAFFOLD FAIL: exit 0 but $expected is missing"
  exit 1
fi
echo "SCAFFOLD OK: exit 0 and $expected exists"
```

It runs your command with your normal permissions in a temporary folder, so give it only commands you would run by hand. It does not clean up the folder. It does not look inside the project, so it cannot tell a good template from a broken one.

{{< /details >}}

My five runs of it, with the exact commands that the guides and the release notes name:

```text
pinned 3.0.0           SCAFFOLD FAIL: exit 1 (first stderr line: Create Cloudflare has been retired.)
Vue guide line         SCAFFOLD FAIL: exit 1 (first stderr line: Create Cloudflare has been retired.)
TanStack guide line    SCAFFOLD FAIL: exit 1 (first stderr line: Create Cloudflare has been retired.)
create-cloudflare@2    SCAFFOLD OK: exit 0 and my-worker/package.json exists
cf init                SCAFFOLD OK: exit 0 and my-worker/cloudflare.config.ts exists
```

Run it weekly on the one command your README tells a new person to type. A scheduled job is a better fit than a pull request check, because the thing that changes is outside your repository:

```yaml
name: scaffold-smoke
on:
  schedule:
    - cron: "0 1 * * 1"   # Monday, 08:00 Jakarta
  workflow_dispatch: {}
jobs:
  smoke:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: bash scripts/scaffold-smoke.sh my-worker/cloudflare.config.ts -- npx --yes cf@1.3.0 init my-worker --no-install --package-manager npm
```

Pin `cf` to an exact version in that line, as I did, and change the pin on purpose. A smoke test that runs `@latest` tells you about today. A pinned one tells you what you chose.

## Rules I would write down

- **Name the command and the version in your README.** Not `npm create cloudflare`, but the exact line, with the Node version it needs. "Latest" is a date, not a version.
- **Do not copy a line from a vendor guide into your own docs without running it.** The guides are right on the day they are published and drift after. Running it takes a minute.
- **Treat "a tool that starts another tool" as two dependencies.** Wrangler pinned in the lockfile did not protect `init`. Write down the second tool next to the first.
- **Decide before you migrate which config file wins.** After `cf migrate` on my toy, two files described one Worker. Delete one in the same pull request or write the rule in the README.
- **Let the dry run be a dry run.** `cf migrate --dry-run` ignored my uncommitted edit. The real run did not. Read the preview, commit, then run it.

## What I did and did not verify

- **Read live on Dec 23:** the create-cloudflare 3.0.0 and Wrangler 4.177.0 release notes on GitHub, the npm registry entries for `create-cloudflare`, `wrangler` and `cf`, Cloudflare's CLI changelog (Dec 8 entry), the "Deploy your first Worker" page, the "Migrate a Wrangler project" page, and nine framework guide pages.
- **Ran:** the seven commands in the table, in empty folders with a throwaway home directory and telemetry switched off, on Node 26.12.1 and npm 12.2.2; `cf migrate` five times on two toy projects (three dry runs and two real runs).
- **Not done:** any command that needs a Cloudflare login (`cf deploy`, `cf dev` against real bindings, `wrangler init --from-dash`), any run on Windows or on Node 20, any framework scaffold through `cf init` (Astro, Next.js and the rest), any check of whether a laptop with an old npm cache still runs the old scaffolder, and the other 10 guide pages I could not find.
- **Not claimed:** that Cloudflare will leave the old lines in place, that route A is supported for long, that `cf` replaces Wrangler for every project, or that your own scripts call the retired command.

## What you should do Monday morning

1. Search every repository for the old command: `grep -rnE "create[ -]cloudflare|wrangler init" . --include="*.md" --include="*.json" --include="*.yml" --include="*.yaml" --include="*.sh" --include="Dockerfile" --exclude-dir=node_modules --exclude-dir=.git`. Write down the files, even if the answer is "none."
2. For each hit, decide: stay on `create-cloudflare@2` for now, or move to `cf init`. Write the choice and the date in the file you just found.
3. Open your README's first-time setup. Run the Cloudflare line in an empty folder with `scaffold-smoke.sh`. If it fails, fix the line before the next person joins.
4. If you use `cf init`, check `engines` in the generated `package.json` against the Node version in your CI image.
5. If a project already has a `wrangler.jsonc` and nobody asked you to move, leave it. If you try `cf migrate`, do it on a branch, run `--dry-run` first, commit, then run it for real, and decide which config file stays.
6. If you teach or onboard people on Cloudflare, send them the `cf init` line this week and tell them some framework guides still show the old one.

More on the tools that new people type on day one: [developer tools notes](/developer-tools/), the [start here page](/start-here/), and a related Cloudflare check in [Workers AI retired model ids: grep your config](/blog/workers-ai-retired-model-ids-grep-config/).

## Further reading

{{< source href="https://github.com/cloudflare/workers-sdk/releases/tag/create-cloudflare%403.0.0" label="create-cloudflare 3.0.0 release notes: Retire the Create Cloudflare scaffolding CLI" >}}

{{< source href="https://github.com/cloudflare/workers-sdk/releases/tag/wrangler%404.177.0" label="Wrangler 4.177.0 release notes: wrangler init guidance and the --from-dash exception" >}}

{{< source href="https://developers.cloudflare.com/changelog/post/2026-12-08-general-availability/" label="Cloudflare changelog, Dec 8, 2026: Cloudflare CLI (cf) 1.0 is generally available" >}}

{{< source href="https://developers.cloudflare.com/cf/wrangler/migrate/" label="Cloudflare docs: Migrate a Wrangler project with cf migrate" >}}
