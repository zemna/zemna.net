---
title: "TypeScript 7 and Vue: tsc --runExternalCode vs vue-tsc"
date: 2026-12-22T07:00:00+07:00
draft: false
slug: "type-checker-can-start-a-program-from-node-modules"
description: "TypeScript 7.1 can check .vue files through a content mapper with tsc --runExternalCode. See which setup works, what fails, and the security catch."
answer: "TypeScript 7.1 can check `.vue` files without `vue-tsc`, through a plugin called a content mapper and the flag `tsc --runExternalCode`. In my test it worked with `@vue/content-mapper@alpha`, and the default install without `@alpha` checked nothing. The flag starts a program from `node_modules` that can read your environment variables, so do not use it in a job that holds deploy keys."
topics: ["frontend"]
tags: ["typescript", "tsc", "vue", "vue-tsc", "content-mappers", "ci", "node-modules", "change-control"]
cover: /covers/type-checker-can-start-a-program-from-node-modules.png
seo:
  primaryQuery: "tsc --runExternalCode content mapper ci"
  secondaryQueries:
    - "vue-tsc vs tsc content mapper typescript 7.1"
    - "typescript content mappers security ci environment variables"
    - "vue-tsc ERR_PACKAGE_PATH_NOT_EXPORTED typescript 7"
---

Look at the type-check line in your CI file. In most Vue projects it reads `vue-tsc --noEmit`. Since Dec 17 it can be rewritten as `tsc --runExternalCode`, and the name of the flag is not decoration. It means "yes, you may start a program from my `node_modules` folder."

If you review that pull request, you are not judging a speed trick. You are deciding which program runs on your build machine, who chose it, and what else that machine holds while it runs. The question is not whether it demos well; it is whether the job that carries the flag also carries your deploy keys.

I tested it in throwaway folders this morning. Five runs showed what the flag does and what the started program sees. Three installs showed what a Vue project gets today. The commands are below.

<!--more-->

{{< note type="note" title="Written Dec 22 at about 08:00 Jakarta time" >}}
Everything Microsoft, the Vue team and the other authors say comes from pages I opened this morning. Everything marked "I ran" happened in empty folders on a server of mine, with a harmless stand-in program and a fake token. No real CI job, no company repository, no editor and no untrusted pull request was involved. The Vue mapper is an alpha release, so any result about it is a snapshot of Dec 22.
{{< /note >}}

## What a content mapper is, in plain words

`tsc` is the TypeScript checker. It reads your `.ts` files, finds type mistakes and prints errors. It has never understood a `.vue` file, because that file is not TypeScript. It is a mix of a script block, a template and styles.

For years Vue projects solved this with a second command, `vue-tsc`. That tool wraps `tsc` from the outside and teaches it to read `.vue` files. TypeScript 7 is a new compiler written in Go, and the old wrapping trick has nothing to wrap.

The TypeScript team's answer, announced on Dec 17, is a plugin point called a **content mapper**. In the announcement's words: "A content mapper can be registered with a specific file extension, and is able to produce a virtual representation of a file for TypeScript to see." You list the mapper in `tsconfig.json`, and `tsc` asks it to turn each `.vue` file into TypeScript it can check.

The sentence that matters for CI comes a few lines later: "Content mappers are effectively arbitrary executables that TypeScript dispatches to, so the `--runExternalCode` flag makes that explicit." A mapper is a program that `tsc` starts, talks to, and trusts to answer honestly. The registration looks like this:

```json
{
  "compilerOptions": { "noEmit": true, "strict": true },
  "include": ["src"],
  "contentMappers": [{ "package": "@vue/content-mapper" }]
}
```

The package says what to start in its own `package.json`. For the Vue mapper, the npm registry shows `"exec": ["node", "start.js"]` and `"extensions": [".vue"]`. So registering that package means "run `node start.js` from inside that package whenever a `.vue` file is in the program."

## Five runs in a throwaway folder

I wanted to see the flag work, not read about it. Install TypeScript 7.1.2, then write a fake mapper that only notes that it was started. It reads no files and uses no network.

```bash
mkdir proj && cd proj && npm init -y
npm install -D typescript@7.1.2        # npm "latest" on Dec 22
mkdir -p node_modules/demo-mapper src
```

```json
{
  "name": "demo-mapper",
  "version": "0.0.1",
  "typescript": { "contentMapper": { "exec": ["node", "mapper.js"], "extensions": [".demo"] } }
}
```

```js
// node_modules/demo-mapper/mapper.js - a harmless stand-in
const fs = require('fs');
const keys = Object.keys(process.env).filter(k => k.startsWith('FAKE_CI_'));
fs.appendFileSync('/opt/data/tmp/tsmap/ran.log',
  `started pid=${process.pid} sees=${keys.join(',') || 'none'} value=${process.env.FAKE_CI_TOKEN}\n`);
process.exit(0);
```

The project's `tsconfig.json` registers `demo-mapper` and includes one file, `src/Card.demo`. Then I ran `tsc` in different ways and checked whether the log file appeared.

| Run | What the config said | Flag | What happened |
|---|---|---|---|
| 1 | `demo-mapper` registered | no | `error TS18068: Content mappers require the '--runExternalCode' command line flag to be enabled.` Exit code 2. The log file never appeared, so nothing started. |
| 2 | `demo-mapper` registered | yes | The stand-in started, with the package folder as its working directory. `tsc` then failed with `error TS18099: The content mapper 'demo-mapper' could not be initialized`, because my stand-in does not speak the protocol. Exit code 2. |
| 3 | My own `tsconfig` registered nothing, but it extends a shared preset that does | yes | The stand-in started anyway. Same `TS18099`, exit code 2. |
| 4 | Nothing registered anywhere | yes | Nothing started. Exit code 0. |
| 5 | Same as run 2, with `FAKE_CI_TOKEN=demo-not-a-real-token` set first | yes | The stand-in's log line shows it saw `FAKE_CI_TOKEN` and its value. |

Three things in that table are worth saying out loud.

First, **without the flag, a registered mapper stops the build.** The handbook page says that without the flag "TypeScript will ignore content mappers." The 7.1.2 I ran does not ignore it; it prints `TS18068` and exits with 2. That is better for CI, because a skipped check cannot pass silently. It is also a gap between the docs and the release, so test your own version.

Second, **the flag alone runs nothing.** Run 4 had the flag and nothing registered, and nothing started. The flag does not install or invent a program. It permits the programs that some `tsconfig` already named.

Third, **"some `tsconfig`" is wider than the file in front of you.** That is run 3.

![Five numbered runs of tsc 7.1.2: no flag stops with error TS18068, flag with a registered mapper starts it, a mapper registered by a shared preset starts it, flag with nothing registered starts nothing, and the started stand-in sees a fake token](/img/type-checker-can-start-a-program-from-node-modules-1.png)

## A shared preset can register a mapper for you

Many teams keep one shared TypeScript config in a package, so ten repositories agree on `strict` and module settings. A project then says `"extends": "@acme/tsconfig/base.json"` and inherits everything inside.

In run 3, the preset held the registration:

```json
{
  "compilerOptions": { "noEmit": true, "strict": true, "module": "esnext", "moduleResolution": "bundler", "target": "es2022" },
  "contentMappers": [{ "package": "demo-mapper" }]
}
```

My project file said only `"extends": "@acme/tsconfig/base.json"` and `"include": ["src"]`. With the flag on, the stand-in started. Nothing in the project's own file mentioned a mapper.

That is how shared config is meant to work, and it is useful. It also means a new version of the preset package can add a mapper to every repository that extends it. I did not test a malicious preset and do not claim any real preset does this. I tested the mechanism: registration travels with `extends`.

One more fact from the same folder. I tried `tsc --showConfig` to see the merged result, hoping it would list the mappers. In 7.1.2 it printed the compiler options and the file list and **no `contentMappers` entry**, for both the plain config and the preset config. It started nothing either. So that command cannot answer "what will run?" for you.

![A chain of four boxes: the project tsconfig, the shared preset package it extends, the mapper package the preset registers, and the exec line node mapper.js that tsc starts](/img/type-checker-can-start-a-program-from-node-modules-2.png)

## The started program sees your environment

Run 5 is the one I want you to remember. I set a fake variable named `FAKE_CI_TOKEN`, ran `tsc --runExternalCode`, and the stand-in reported the name and the value.

This is not a bug and not special to TypeScript. A program started by another process normally inherits its environment variables. Your package scripts, test runner and install scripts already work that way. A mapper is one more program in a job that already runs many.

So I want to be fair about the size of the risk. If your type-check job already runs `npm ci`, a build and your tests, the flag does not move you from safe to unsafe. A job that runs project code has already agreed to run project code.

The flag matters in a narrower case: the type-check job holds more than it needs. In many CI files, the environment is shared across steps. A token for the package registry or a cloud key for deployment sits in the same job that compiles types. Then the new program inherits all of it, and the review question becomes "does this job need those secrets at all?" The answer is usually no, and the flag is a good day to fix that.

Colin McDonnell, who built a mapper himself and says so in his Dec 20 essay, notes that "a mapper doesn't have to be written in JavaScript - it can shell out to Rust or Go, or talk to a live database." For a CI owner that is a reason to read the `exec` line before the package goes in.

## What a Vue project gets today

The reason most readers care is `.vue` files. I installed three setups in separate empty folders, each with one component that has a deliberate mistake on line 4: a number assigned to a variable typed as a string.

```vue
<script setup lang="ts">
import { ref } from 'vue'
const count = ref<number>(0)
const label: string = count.value   // deliberate type error
</script>
```

| Setup (all with `typescript@7.1.2`, `vue@3.5.48`) | Result |
|---|---|
| `@vue/content-mapper@alpha`, which was `4.0.0-alpha.16`, registered in `tsconfig.json`, run with `tsc --runExternalCode` | `src/Card.vue(4,7): error TS2322: Type 'number' is not assignable to type 'string'.` Exit code 2. It caught the mistake and pointed at the right line and column. |
| `@vue/content-mapper` with no tag, which npm resolved to `4.0.0-alpha.0` | `error TS2307: Cannot find module './Card.vue'` and `error TS18141: Content mapper '@vue/content-mapper' must specify 'extensions' in tsconfig or its package manifest`. Exit code 2. It checked nothing. |
| `vue-tsc@3.4.4`, run with `vue-tsc --noEmit` | A crash before any checking: `Error [ERR_PACKAGE_PATH_NOT_EXPORTED]: Package subpath './lib/tsc' is not defined by "exports"` in TypeScript's `package.json`. Exit code 1. |

**The default install of the Vue mapper is the wrong one.** On the npm registry the `latest` tag of `@vue/content-mapper` points at `4.0.0-alpha.0`, while the `alpha` tag points at `4.0.0-alpha.16`, published Dec 21 at 22:29 UTC. Versions `alpha.13`, `.14`, `.15` and `.16` appeared on Dec 17, 18, 19 and 21. A package that moves every day or two must be pinned to an exact version, and you must read the version that actually got installed, not the one you meant.

**The old tool and the new compiler do not mix.** The `peerDependencies` of `vue-tsc@3.4.4` say `"typescript": ">=5.0.0"`. That range allows TypeScript 7.1.2. In my run, `npm install` finished with exit code 0 and two `ERESOLVE overriding peer dependency` warnings, easy lines to skim past. At runtime `vue-tsc` looked for a file path that TypeScript 7 does not export, and died. If your repository uses `vue-tsc` and an automatic update moves `typescript` to 7, the install passes and the type-check step fails later. The version range in the manifest is a promise about install, not a test of behavior.

I am not saying `vue-tsc` is abandoned. The Vue Language Tools project answered that question on Dec 7, in an issue reply its bot posted on behalf of maintainer johnsoncodehk. The Vue mapper "is an alpha," and "`vue-tsc` 3.x on the `master` branch is the released line and keeps receiving fixes." Read that as two lines running side by side, with the mapper the newer and less finished one.

Hear the cautious voice too. On Oct 24, during the TypeScript 7.1 beta, Alexander Opalic migrated a demo app and the Directus admin app. His answer to "Should you migrate today?" was "Not on a team project," because editor support "isn't ready." That post is two months old and written against a beta, and I did not test the editor, so I cannot say what has changed. A check that passes in a terminal is not the same as your whole team's editors working.

![Three installs side by side: the Vue mapper alpha 16 reports the type error on line 4, the default latest alpha 0 reports a missing extensions error, and vue-tsc 3.4.4 on TypeScript 7.1.2 crashes before checking](/img/type-checker-can-start-a-program-from-node-modules-3.png)

## A read-only scanner for the question "what would run?"

Since `--showConfig` does not answer it, I wrote a small script. It reads `tsconfig.json`, follows `extends` (relative paths and packages), and for every registered mapper prints where it was declared and the exact command the package says it starts. It parses files and prints text. It never starts a mapper.

```bash
node list-content-mappers.mjs tsconfig.json
```

Here is its output on two of my throwaway projects. The first one is the preset case, and it shows the file that declared the mapper, which is the point.

```text
declared in : /opt/data/tmp/tsmap/proj/node_modules/@acme/tsconfig/base.json
package     : demo-mapper
would run   : node mapper.js

declared in : /opt/data/tmp/tsmap/vueproj/tsconfig.json
package     : @vue/content-mapper
would run   : node start.js
```

For the project with nothing registered it prints `No contentMappers found in this tsconfig chain.` I checked that no stand-in log file appeared after any of these runs, so the scanner starts nothing.

{{< details summary="The full script (70 lines, read-only)" >}}

```js {linenos=inline}
// list-content-mappers.mjs  (read-only: parses JSON files, never starts anything)
// Usage: node list-content-mappers.mjs [tsconfig.json]
import { readFileSync, existsSync } from "node:fs";
import { dirname, resolve, join } from "node:path";

const start = resolve(process.argv[2] ?? "tsconfig.json");

// tsconfig allows comments and trailing commas; strip them the simple way.
function readJsonc(file) {
  const text = readFileSync(file, "utf8")
    .replace(/\/\*[\s\S]*?\*\//g, "")
    .replace(/^\s*\/\/.*$/gm, "")
    .replace(/,(\s*[}\]])/g, "$1");
  return JSON.parse(text);
}

// Find a package folder by walking up node_modules from a starting folder.
function findPackageDir(name, fromDir) {
  for (let dir = fromDir; ; dir = dirname(dir)) {
    const candidate = join(dir, "node_modules", name);
    if (existsSync(join(candidate, "package.json"))) return candidate;
    if (dirname(dir) === dir) return null;
  }
}

// Resolve one "extends" value to a file path.
function resolveExtends(spec, fromDir) {
  if (spec.startsWith(".") || spec.startsWith("/")) {
    const p = resolve(fromDir, spec);
    return existsSync(p) ? p : existsSync(p + ".json") ? p + ".json" : null;
  }
  const [scopeOrName, ...rest] = spec.split("/");
  const pkgName = scopeOrName.startsWith("@") ? `${scopeOrName}/${rest.shift()}` : scopeOrName;
  const dir = findPackageDir(pkgName, fromDir);
  if (!dir) return null;
  const sub = rest.join("/") || "tsconfig.json";
  const p = join(dir, sub);
  return existsSync(p) ? p : existsSync(p + ".json") ? p + ".json" : null;
}

const seen = new Set();
const rows = [];
function walk(file) {
  if (seen.has(file)) return;
  seen.add(file);
  const cfg = readJsonc(file);
  for (const m of cfg.contentMappers ?? []) {
    const dir = findPackageDir(m.package, dirname(file));
    let exec = "(package not found)";
    if (dir) {
      const pkg = JSON.parse(readFileSync(join(dir, "package.json"), "utf8"));
      const cm = pkg.typescript?.contentMapper;
      exec = cm?.exec ? cm.exec.join(" ") : "(no typescript.contentMapper.exec)";
    }
    rows.push({ declaredIn: file, package: m.package, runs: exec });
  }
  for (const e of [].concat(cfg.extends ?? [])) {
    const next = resolveExtends(e, dirname(file));
    if (next) walk(next);
    else console.warn(`warning: could not resolve extends "${e}" from ${file}`);
  }
}

walk(start);
if (rows.length === 0) console.log("No contentMappers found in this tsconfig chain.");
for (const r of rows) {
  console.log(`declared in : ${r.declaredIn}`);
  console.log(`package     : ${r.package}`);
  console.log(`would run   : ${r.runs}\n`);
}
```

Limits: the comment stripper is crude. It eats part of a glob such as `src/**/*.vue` (harmless here, the script never reads globs), but a stray `/*` in one string and `*/` in another makes the JSON unparseable and the script stops with an error. It finds `extends` packages by a plain folder lookup, so a config reachable only through an `exports` map is not followed and you get a warning. It ignores each mapper's `include` and `extensions` overrides. Treat the output as a prompt to read the files, not as proof.

{{< /details >}}

{{< field-note title="Field note" >}}
In a Laravel and Vue (Inertia) repository, the type-check usually grows as one more line in the job that already builds the assets. That is the natural place for it, and it is the reason this flag deserves a pause: the build job is often the most privileged job in the repository. I have not moved any of my own projects to a mapper, and after this test I would not add the flag to that job. I would split it: a type-check job with no deploy keys and a read-only token, and a separate build-and-deploy job that starts only after the check passes. The split costs a few lines of CI config and one extra `npm ci`, and "what can the type checker see?" becomes "almost nothing." More on that lane split is on the [Laravel and Vue SaaS page](/laravel-vue-saas/).
{{< /field-note >}}

## Rules I would write into the CI file

None of these need a new tool.

- **The flag goes in the job that needs it, and only there.** Not in a shared `package.json` script that every job calls. A script named `typecheck` that quietly contains `--runExternalCode` is a rule nobody sees.
- **That job holds no secrets it does not use.** No deploy keys, no publish tokens. On GitHub Actions, give the job a read-only token and run it on the normal pull request trigger, the one that does not hand secrets to pull requests from forks.
- **Every new mapper arrives with three lines in the pull request.** The package name and exact version, the `exec` line the scanner prints, and the name of the job that runs it. If the author cannot fill in the second line, the review is not finished.
- **A mapper is pinned to an exact version.** No `^`, no `latest`, no tag. This week's Vue mapper moved four versions in five days. A preset package gets the same review as code, because a new `contentMappers` entry in it is a new dependency.

The method is the one from my [GitHub CLI token-copy post](/blog/github-cli-logout-kills-saved-token-copies/), with a different object: find every program your tools can start, and write down who chose it. The [Node 26 check that stops a build](/blog/node-26-json-parse-flaw-check-that-stops-a-build/) shows how to make a CI job fail on purpose, which the pinned-version rule needs.

## What I did and did not verify

- **Read live on Dec 22:** the TypeScript 7.1 announcement (Dec 17), the handbook page on content mappers, Colin McDonnell's essay (Dec 20), the Vue Language Tools issue reply (Dec 7), Alexander Opalic's post (Oct 24), and the npm registry entries for `typescript`, `@vue/content-mapper` and `vue-tsc`.
- **Ran:** TypeScript 7.1.2 in empty folders, a harmless stand-in mapper, the five runs in the table, three Vue installs with one deliberate type error, and the scanner on those projects.
- **Not done:** any real CI job, any editor or workspace-trust prompt, any large Vue app, any malicious mapper, any pull request from a fork, any mapper for another framework beyond reading its `package.json`.
- **Not claimed:** that any mapper on npm is unsafe, that `vue-tsc` is going away, that your type-check job holds secrets, or how fast the new route is on your code.

## What you should do Monday morning

1. Find your type-check line. Run `grep -n "tsc" package.json .github/workflows/*.yml` and write down what you see. If it says `vue-tsc`, note which `typescript` version your lockfile holds with `npm ls typescript vue-tsc`.
2. If you use `vue-tsc` and your `typescript` is 5 or 6, nothing is broken today. Write the major version into `package.json` as a tight range, for example `"typescript": "~6.0.3"` if you are on 6.0, so an automatic update cannot move you to 7 without a person choosing it. My run shows what a silent move does to `vue-tsc`.
3. Search every repository for the word `contentMappers`: `grep -rn "contentMappers" --include="tsconfig*.json" .` and in your shared preset package. Most answers will be "none." Write that down.
4. If something already registers one, run the scanner above and paste its three lines into your team notes: package, declared in, would run.
5. Open the CI file for the type-check job and list the secrets and tokens it can read. Delete the ones it does not use. That pays off even if you never touch a mapper.
6. To try the Vue mapper, use a branch, the exact versions `4.0.0-alpha.16` and `typescript@7.1.2`, and compare its errors with `vue-tsc` on the same files. Do not merge. Test your editor on two machines first.

More on the tools that run on your build machine: [developer tools notes](/developer-tools/), the [start here page](/start-here/), and the Vue-side check in [Vue's latest patch touches Teleport, Transition and SSR CSS variables](/blog/vue-patch-teleport-transition-ssr-retest/).

## Further reading

{{< source href="https://devblogs.microsoft.com/typescript/announcing-typescript-7-1/" label="Announcing TypeScript 7.1 (Dec 17, 2026): the content mappers section and the --runExternalCode note" >}}

{{< source href="https://www.typescriptlang.org/docs/handbook/content-mappers/introduction.html" label="TypeScript handbook: content mappers, configuration and CLI support" >}}

{{< source href="https://colinhacks.com/essays/typescript-content-mappers" label="Colin McDonnell: TypeScript's new Content Mapper API is a big deal (Dec 20, 2026)" >}}

{{< source href="https://github.com/vuejs/language-tools/issues/6167" label="Vue Language Tools issue 6167: the maintainers on vue-tsc and the Vue content mapper" >}}
