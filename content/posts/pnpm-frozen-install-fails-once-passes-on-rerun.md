---
title: "pnpm --frozen-lockfile Fails in CI, Then Passes on Re-run"
date: 2026-12-26T07:00:00+07:00
draft: false
slug: "pnpm-frozen-install-fails-once-passes-on-rerun"
description: "Why pnpm install --frozen-lockfile can fail once and pass on the second run, how a deploy can miss a package, and a CI check that catches both."
answer: "If `pnpm install --frozen-lockfile` fails with `ERR_PNPM_NO_LOCKFILE` and passes on a re-run, the first run probably wrote the missing `pnpm-lock.yaml` for you. pnpm 12.30.1 does this when a `node_modules` folder is left over. Version 12.31.0 fixed it. Commit the lockfile, update pnpm, and do not retry a failed install."
topics: ["developer-tools"]
tags: ["pnpm", "lockfile", "ci", "docker", "frozen-lockfile", "pnpm-deploy", "node"]
cover: /covers/pnpm-frozen-install-fails-once-passes-on-rerun.png
seo:
  primaryQuery: "pnpm install --frozen-lockfile fails then passes on re-run"
  secondaryQueries:
    - "pnpm deploy --frozen-lockfile ERR_PNPM_OUTDATED_LOCKFILE"
    - "pnpm deploy missing dependency stale lockfile"
    - "pnpm 12.31.0 frozen lockfile deploy dry-run"
---

A CI job goes red. Someone clicks Re-run. It goes green. Nobody changes a line, and everyone moves on.

For one specific pnpm setup, that is not a flaky test and not a slow network. The command itself fails on the first run and passes on the second, because the first run quietly writes the file the second run needs. I reproduced it this morning on pnpm 12.30.1, the version npm hands out today. On pnpm 12.31.0, published on Dec 25, the same two runs both fail, which is what a check called "frozen" should do.

The same release closes a second hole that I care about more. `pnpm deploy --frozen-lockfile` used to exit 0 when the lockfile was behind `package.json`, and the folder it produced was missing a package. I ran the app from that folder and it crashed on the first `require`.

The question is not whether your pipeline has this. The question is whether it would show you, or whether the green tick on run two is the only thing anyone sees.

<!--more-->

{{< note type="note" title="Written Dec 26 morning, Jakarta time" >}}
Everything marked "I ran" happened in scratch folders on a Linux server of mine: pnpm 12.30.1 and 12.31.0 installed side by side with npm, Node v26.12.1, npm 12.2.2, two tiny packages (`ms` 2.1.3 and `is-odd` 3.0.1). I did not use a real CI runner and I did not build a Docker image. pnpm 12.31.0 is on the npm tag `next-12`, not `latest`. If you read this later, run the short checks below on your own pnpm and trust them over my tables.
{{< /note >}}

## Three words, in plain language

**Lockfile.** `pnpm-lock.yaml` is the list of exact package versions that were installed last time. You commit it, so every machine installs the same thing.

**Frozen.** `--frozen-lockfile` means: install exactly what the lockfile says, fail if `package.json` disagrees, and never edit the lockfile. In CI that is the point. The build should be the thing you tested.

**Deploy.** `pnpm deploy` copies one project out of a workspace (a repo with several packages) into a folder with only that project's dependencies. People use it in Docker builds so the final image does not carry the whole monorepo.

The pnpm docs say that for `pnpm install`, frozen is on by default in CI "if a lockfile is present". For deploy the docs say the opposite: "Unlike `pnpm install`, `pnpm deploy` does not turn it on by default in CI." Keep that second sentence in mind, it matters later.

## What the 12.31.0 notes say changed

The release was published on GitHub on Dec 25 at 01:17 UTC. Four lines in the notes are the ones this post tests. The first is about the install:

> `pnpm install --frozen-lockfile` no longer creates a missing `pnpm-lock.yaml` from the contents of `node_modules`. Previously the first run failed but wrote the file, so a second run passed

The second and third are about deploy:

> `pnpm deploy --frozen-lockfile` now fails with `ERR_PNPM_OUTDATED_LOCKFILE` when the lockfile is not in sync with the `package.json` of the deployed project or of a workspace project deployed with it.

The notes add that "Previously the deploy ignored both and succeeded", and for the dry-run flag:

> `pnpm deploy --dry-run` now fails with `ERR_PNPM_DEPLOY_DRY_RUN` before it writes anything. Before, it ignored the flag and ran a full deploy

The fourth is about two folders in a workspace that share a name:

> `pnpm install` now fails when a dependency such as `workspace:*` matches two workspace projects that have the same name and version. The error names the directories of both projects. Previously pnpm linked one of them without a warning

Those are the maintainers' words. I wanted to see each "previously" happen on a real folder before writing about it.

### The version trap

Here is the part that changes who needs to read this. On the npm registry this morning, `latest` is 12.30.1 (published Dec 17) and 12.31.0 (published Dec 25) sits on the tag `next-12`. A pipeline that takes pnpm from `latest`, or pins a 12.30.x version, runs the old behavior today. A pipeline pinned to 12.31.0 runs the new one. The pnpm docs pages I read this morning already describe the new deploy behavior, so the docs are ahead of `latest`. I did not install pnpm globally; I installed each version into its own folder.

## How I set it up

No global install, no system change. Each pnpm version lives in its own folder, and each run gets its own `HOME` and package store.

```bash
mkdir p30 p31
(cd p30 && npm init -y && npm install --save-exact pnpm@12.30.1)
(cd p31 && npm init -y && npm install --save-exact pnpm@12.31.0)

export CI=1 NO_COLOR=1 HOME=/scratch/home-v30
PNPM="p30/node_modules/.bin/pnpm --store-dir /scratch/store-v30"
```

`npm` printed a warning that pnpm has install scripts it skipped. Both binaries still ran, and `pnpm -v` printed 12.30.1 and 12.31.0. Every case below ran once per version, in a fresh folder, with `timeout 150` around the command and the exit code saved.

## Case 1: the frozen install that passes on run two

The setup is a project with one dependency, a lockfile that was never committed, and a `node_modules` folder left behind. On a real pipeline that folder could come from a restored cache or a reused runner. I built it by hand:

```bash
echo '{"name":"c2","version":"1.0.0","private":true,"dependencies":{"ms":"2.1.3"}}' > package.json
$PNPM install                      # creates pnpm-lock.yaml and node_modules
rm pnpm-lock.yaml                  # the lockfile goes missing, node_modules stays
$PNPM install --frozen-lockfile    # run 1
$PNPM install --frozen-lockfile    # run 2
```

| pnpm | run 1 | run 2 | lockfile on disk after |
|---|---|---|---|
| 12.30.1 | exit 1, `ERR_PNPM_NO_LOCKFILE` | exit 0, "Lockfile is up to date" | yes, written by run 1 |
| 12.31.0 | exit 1, `ERR_PNPM_NO_LOCKFILE` | exit 1, `ERR_PNPM_NO_LOCKFILE` | no |

That is the notes' sentence, reproduced. On 12.30.1 the first run prints an error and still leaves a `pnpm-lock.yaml` behind. The second run reads that file and reports it up to date.

Three more results belong next to it, because they show where the edges are.

- **No `node_modules`, no lockfile:** both versions fail on both runs with `ERR_PNPM_NO_LOCKFILE`. The odd behavior needs the leftover folder.
- **`package.json` edited after the lockfile was deleted:** I installed `ms` 2.1.2, deleted the lockfile, changed `package.json` to 2.1.3, then ran the frozen install twice. Both versions failed both runs and wrote no lockfile. So the quirk only shows up when `node_modules` still matches `package.json`. That is a null result, and I am keeping it.
- **A bare `pnpm install` in CI with no lockfile and no flag:** exit 0 on both versions, and a new lockfile written. That matches the docs, where frozen is on in CI only "if a lockfile is present". A green job without a committed lockfile has two roads, and only one of them was fixed in 12.31.0.

![Table of six cases run on pnpm 12.30.1 and 12.31.0 with exit codes: five cases exit 0 on 12.30.1 and exit 1 on 12.31.0, one case fails on both](/img/pnpm-frozen-install-fails-once-passes-on-rerun-1.png)

## Case 2: the deploy that shipped without a package

This one is the case I would lose sleep over. The workspace has two projects, `app` and `lib`. `app` depends on `ms` and on `lib`. I installed once to make the lockfile, then added `is-odd` to `app/package.json` and wrote `app/index.js` so it really requires it, without regenerating the lockfile. That is what a pull request looks like when someone forgets to commit the lockfile change.

```bash
$PNPM install
# edit packages/app/package.json: add "is-odd": "3.0.1"
echo "console.log(require('ms')(60000), require('is-odd')(3))" > packages/app/index.js

$PNPM --filter app deploy --frozen-lockfile ../out
(cd ../out && node index.js)
```

On 12.30.1 the deploy exited 0 and printed a clean install summary. The output folder had `ms` and `lib` in `node_modules`, and its `package.json` listed only those two. Then `node index.js` in that folder exited 1:

```text
Error: Cannot find module 'is-odd'
code: 'MODULE_NOT_FOUND'
```

On 12.31.0 the same command exited 1 with `ERR_PNPM_OUTDATED_LOCKFILE`, named `is-odd` as the added dependency in `packages/app`, and wrote no folder at all.

![Diagram: package.json lists ms and is-odd, the old lockfile lists only ms, the deploy folder is missing is-odd; 12.30.1 exits 0 then fails at runtime, 12.31.0 exits 1 with ERR_PNPM_OUTDATED_LOCKFILE](/img/pnpm-frozen-install-fails-once-passes-on-rerun-2.png)

Now the part the release notes do not shout. I ran the same deploy a second time on both versions, with `CI=1` and **without** the flag. Both versions exited 0 and both folders were missing `is-odd`. The docs say why: deploy does not turn frozen on by default in CI. So 12.31.0 only protects the pipelines that pass the flag, or set `frozenLockfile` in their config. A pipeline that never wrote the flag gets nothing from the upgrade.

The plain `pnpm install` on the same stale folder, in CI, without the flag, failed on both versions. That is the default-on behavior the docs describe for install.

### The three smaller deploy and workspace cases

| Case | 12.30.1 | 12.31.0 |
|---|---|---|
| `deploy --frozen-lockfile`, lockfile deleted | exit 0, warning "Shared lockfile not found. Falling back to installing without a lockfile." | exit 1, `ERR_PNPM_NO_LOCKFILE` |
| `deploy --dry-run` | exit 0, a full deploy ran, the output folder exists | exit 1, `ERR_PNPM_DEPLOY_DRY_RUN`, no folder |
| two projects named `shared`, same version, `app` depends on `workspace:*` | exit 0, `app/node_modules/shared` pointed at `packages/two` | exit 1, `ERR_PNPM_AMBIGUOUS_WORKSPACE_PACKAGE`, both directories named |

On the dry run: the docs now say a deploy "cannot run without writing the target directory", so refusing the flag is the honest behavior. On 12.30.1, the flag looked like a safe preview and did the real thing.

The first row deserves a second look. On 12.30.1 a deploy with the flag and no lockfile did not fail. It installed without a lockfile, which means it resolved versions fresh from the registry at build time. My packages were pinned to exact versions, so both folders ended up with the same files. If your `package.json` uses ranges like `^2.0.0`, that fallback is the run where today's newest version gets in. I did not build that variant, so I am telling you the mechanism, not a result.

{{< field-note title="Field note" >}}
A Laravel and Vue SaaS usually has exactly one Node step: a Docker stage that installs front-end packages and builds the assets, then hands the result to the PHP image. That is the place where a missing lockfile or a stale lockfile turns into a different build without any error. I have not seen either case break a production app of mine. I built both by hand on a scratch folder, so I do not know how often a real pipeline hits them. What I would write down is who is allowed to create the lockfile (a developer, in a commit, never the install step), and which line in the pipeline would turn red if somebody forgot. The [Laravel and Vue SaaS page](/laravel-vue-saas/) lists the kind of projects where that one Node stage is the only pnpm in the building.
{{< /field-note >}}

## A guard that works on both versions

Upgrading pnpm fixes the install case and half of the deploy case. A guard in your own pipeline catches them on any version, and it keeps working after you upgrade. Three checks, in order:

1. Is `pnpm-lock.yaml` committed? If not, stop. The install must not be the thing that creates it.
2. Does the frozen install pass on the first try? If not, stop. No retry step.
3. Did the install change the lockfile? If yes, stop.

```bash
#!/bin/bash
# ci-lockfile-guard.sh  (run from the repo root, in place of a bare frozen install)
set -u

if ! git ls-files --error-unmatch pnpm-lock.yaml >/dev/null 2>&1; then
  echo "GUARD FAIL: pnpm-lock.yaml is not committed. The install must not be the thing that creates it."
  exit 1
fi

pnpm install --frozen-lockfile || { echo "GUARD FAIL: frozen install failed. Do not re-run it, fix the lockfile."; exit 1; }

if ! git diff --quiet -- pnpm-lock.yaml; then
  echo "GUARD FAIL: the install changed pnpm-lock.yaml."
  exit 1
fi

echo "GUARD OK: committed lockfile, install passed on the first run, lockfile unchanged."
```

For deploy, add a second check after it. It reads the dependencies from the source `package.json` and confirms each one is in the deployed `node_modules`:

```js
// deploy-deps-guard.mjs   usage: node deploy-deps-guard.mjs <source package.json> <deploy folder>
import { readFileSync, existsSync } from 'node:fs'
import { join } from 'node:path'

const [src, out] = process.argv.slice(2)
const pkg = JSON.parse(readFileSync(src, 'utf8'))
const wanted = Object.keys(pkg.dependencies ?? {})
const missing = wanted.filter((name) => !existsSync(join(out, 'node_modules', name)))

if (missing.length > 0) {
  console.error(`GUARD FAIL: deployed folder is missing: ${missing.join(', ')}`)
  process.exit(1)
}
console.log(`GUARD OK: all ${wanted.length} dependencies from package.json are in the deployed folder`)
```

I ran both against the same folders as above, on both pnpm versions, in scratch git repos:

| Scenario | 12.30.1 | 12.31.0 |
|---|---|---|
| Healthy repo, lockfile committed | GUARD OK, exit 0 | GUARD OK, exit 0 |
| Lockfile never committed, `node_modules` left on disk, guard run twice | GUARD FAIL both times, no lockfile appears | GUARD FAIL both times, no lockfile appears |
| Lockfile committed, `package.json` edited ahead of it | GUARD FAIL, exit 1 | GUARD FAIL, exit 1 |
| Deploy guard on the stale-lockfile deploy folder | GUARD FAIL, "missing: is-odd" | no folder to check, the deploy itself failed |
| Deploy guard on a healthy deploy folder | GUARD OK, 2 of 2 | (not run on this version) |

For the never-committed case, the bare command without the guard behaved as in Case 1. On 12.30.1 the first run exited 1 and left an untracked `pnpm-lock.yaml` in `git status`, the second exited 0. On 12.31.0 both exited 1 and `git status` stayed clean.

![Diagram of the three guard checks, committed lockfile, install on the first try, lockfile unchanged, with test results for three scenarios on both versions](/img/pnpm-frozen-install-fails-once-passes-on-rerun-3.png)

The guard is deliberately small and strict. The deploy guard only checks `dependencies` by name; it does not compare versions, and it does not look at `devDependencies`, because a production deploy should not need them. If you deploy with other flags, run it against your own folder once and see.

## What I did and did not verify

- I verified the install, deploy, dry-run and duplicate-name cases above on the two versions, on one Linux host, with Node v26.12.1.
- I did not run a real CI pipeline, a Docker build, or a restored cache. I built the leftover `node_modules` by hand.
- I did not test the `minimumReleaseAge` fix in the same release. It needs a registry that leaves one version out of its `time` field, and I did not build one. Nothing in this post says anything about it.
- I did not test `pnpm fetch --filter`, `pnpm permissions check`, `unused: prune`, the `Age` column in `pnpm outdated --long`, or the lower peak memory use.
- Two tiny packages are not your dependency tree. Timing and resolution on a real project will differ.
- The release notes and the docs pages are the maintainers' words, read on Dec 26. The docs can change after this post.

## Rules I would write down

- A lockfile is created by a person in a commit, never by a CI step.
- A job that fails and passes on re-run is a failed job. Write down what changed between the two runs before you click Re-run twice.
- A deploy step names its frozen check in the command, not in somebody's memory.
- "Frozen" in the name of a flag proves nothing until you have seen it fail once on purpose.

## What you should do Monday morning

1. Print the pnpm version your pipeline actually uses: add `pnpm -v` as the first line of the install step, and read it from a recent log. Do not read it from the Dockerfile.
2. Run `git ls-files pnpm-lock.yaml` in each repo that has a Node build. If it prints nothing, commit the lockfile before anything else.
3. Search your pipeline files and Dockerfiles for `pnpm deploy`. For each hit, check that `--frozen-lockfile` is in the command or `frozenLockfile` is in the config. Remember that CI does not turn it on for deploy.
4. Replace the bare install step with the guard script, and delete any retry setting on the install step.
5. After a deploy, run `node` once against the deployed folder, or run the deploy guard, before the image is tagged.
6. If you plan to move to 12.31.0, pin the exact version and run your own pipeline once with a deliberately stale lockfile. You want to see it go red before you need it to.

Related pages on this site: [the developer tools hub](/developer-tools/), [the start-here page](/start-here/) and [the AI agent operations hub](/ai-agent-operations/) for the habit of checking what a tool actually did instead of what it printed. Two earlier posts use the same method of running a command on a scratch folder and quoting exit codes: [seven of nine Cloudflare guides still tell you to run a retired command](/blog/npm-create-cloudflare-retired-guides-still-run-it/) and [a cookie that says 42 is now text in Nuxt 5 alpha](/blog/nuxt-5-alpha-cookie-says-42-is-text/). For another case where a sign-out did not do what its name says, see [the GitHub CLI logout post](/blog/github-cli-logout-kills-saved-token-copies/).

## Further reading

{{< source href="https://github.com/pnpm/pnpm/releases/tag/v12.31.0" label="pnpm v12.31.0 release notes (frozen lockfile, deploy, dry-run, workspace names)" >}}

{{< source href="https://pnpm.io/cli/install" label="pnpm install docs: --frozen-lockfile defaults and CI behavior" >}}

{{< source href="https://pnpm.io/cli/deploy" label="pnpm deploy docs: --frozen-lockfile and --dry-run" >}}
