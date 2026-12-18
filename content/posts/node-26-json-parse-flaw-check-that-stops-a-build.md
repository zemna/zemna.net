---
title: "A Bad JSON Body Can Corrupt a Node 26 Process. My Version Check Said Behind for Five Weeks and Stopped Nothing"
date: 2026-12-18T07:00:00+07:00
draft: false
slug: "node-26-json-parse-flaw-check-that-stops-a-build"
description: "Node's Dec 17 notice: a malformed JSON body can corrupt memory in Node 26.15.0 and earlier, and try/catch does not help. A three-line check run on three builds, why the signal was quiet, and a gate that fails the build."
topics: ["tutorials"]
tags: ["nodejs", "json-parse", "security-advisory", "docker", "ci", "patch-management", "v8", "agent-ops"]
cover: /covers/node-26-json-parse-flaw-check-that-stops-a-build.png
seo:
  primaryQuery: "Node.js 26 JSON.parse vulnerability CVE-2026-143945"
  secondaryQueries:
    - "does try catch protect against Node.js JSON.parse memory corruption"
    - "is node:lts Node 26 in Docker"
    - "fail CI build on vulnerable Node.js version"
---

On Nov 12 I ran a small script I had published on this site. It compared the Node on my agent host with the fixed version for its line and printed BEHIND.

Today is Dec 18, and the same host prints the same version, `v26.12.1`. The script did what I built it to do. It told me. The word BEHIND stopped nothing: the host is on the same version five weeks later.

That matters more this week, because Node's Dec 17 notice describes a flaw that a version check would have caught and a `try/catch` will not. The question is not whether you can read your Node version. It is whether reading it can stop a build.

<!--more-->

{{< note type="note" title="Written Dec 18 at about 08:00 Jakarta time" >}}
Everything about the flaw comes from Node's own notice, read live this morning, plus one security vendor's write-up and the public GitHub issue. The three-line check and the gate script below were run by me on three real Node builds. I did not try an exploit, I did not build a Docker image, and I did not test any application of mine for exposure.
{{< /note >}}

## What Node says, in its own words

The notice is titled "Node.js 26.15.1 fixes a critical vulnerability in JSON.parse". The sentences that matter for your week:

> "Node.js 26.15.1 fixes a critical memory corruption vulnerability in `JSON.parse()` that affects every earlier release of the 26.x line."
>
> "Node.js 24 and 22 are not affected."
>
> "Catching the error does not help. An application that wraps `JSON.parse()` in `try`/`catch`, or that relies on a framework's JSON body parser, is still affected."

Plain words for a first-year developer. `JSON.parse()` turns text into data, and it throws an error when the text is broken. V8, the engine inside Node, does the work. Node says that for certain deeply nested, broken documents the parser throws the error as expected, but "the process continues to run with corrupted memory". Your `catch` block runs after the damage, so it cannot undo it.

Two more facts change how you triage:

- Your code does not need to call `JSON.parse` itself. The framework that reads the request body usually does it first.
- An npm update cannot fix it, because the parser ships inside the Node program. Node's words: "Upgrading is the only fix."

The notice also says what a remote attacker can do: crash the process and, "as demonstrated to the project, run arbitrary code on the server". The code-execution demo needed three things, per Node's tests: an endpoint that sends the parsed JSON back in its response, the exact Node binary the exploit was written for, and a connection with no HTTP reverse proxy in between. With nginx in front, the exploit did not work. Node then adds: "These conditions describe the exploit we received and are not a guarantee."

So there are two readings of "am I safe behind a proxy". Node's tests say the code-execution demo failed behind nginx. Node also says the process can still be crashed. I would not plan around the first sentence.

One unknown, in the security vendor Aikido's words: "It is currently unknown whether anyone has exploited the flaw in the wild."

## The check, run on three builds

Aikido's write-up links a public reproducer from a Node GitHub issue. It does not exploit anything. I added `process.version` to the print line. It parses a broken string, catches the error, then splits the same string and checks that a plain array comes back.

```javascript
const t = '[1,\n'.repeat(10000) + '1]';
try { JSON.parse(t); } catch {}
const s = t.split('\n');
console.log(process.version, Array.isArray(s), s.length);
```

On a healthy build, the string splits into `10001` lines and `Array.isArray` is `true`. On an affected build, the answer is wrong. I ran it in a throwaway process with a 30-second timeout, three times per build:

| Build | V8 string | Printed | Exit code |
|---|---|---|---|
| `v26.12.1` (my agent host) | 14.6.202.34-node.40 | `false 3` | 0, three of three runs |
| `v26.15.0` (official tarball) | 14.6.202.34-node.58 | `false 3` | 0, three of three runs |
| `v26.15.1` (official tarball) | 14.6.202.34-node.59 | `true 10001` | 0, three of three runs |

![Three Node builds run the same three lines: two print false 3, the fixed one prints true 10001](/img/node-26-json-parse-flaw-check-that-stops-a-build-1.png)

I downloaded the two tarballs from nodejs.org and checked their SHA-256 against the `SHASUMS256.txt` files on the same site. That proves the files match what the site published, not that the site is right.

Read the exit codes. The affected builds did not crash for me. They returned a wrong answer and exited normally, so a health check that only asks "is the process up" passes. The GitHub issue reporter saw a different ending on their build: after `false 3` their process aborted with a fatal error. I do not know why mine did not.

The reproducer is a state check, not proof that your app is exploitable. Run it in a throwaway process, never inside a service that is taking traffic.

## Where this JSON comes from

The reporter who filed the public issue wrote that they found it "when a service parsed a ~380 KB model output beginning with `[`". That sentence is the part I would read twice if you run AI features. JSON you did not write arrives from more places than a signup form:

- model output that a service parses into a result,
- replies from tools that a coding agent calls,
- webhook bodies from other products,
- anything a queue worker pulls and decodes.

This is my reading, not Node's: put the Node 26 processes that read JSON written by someone else at the front of the line, and Node processes that only build your front end near the back. Node's notice says "a remote, unauthenticated attacker who can send JSON to a Node.js 26 application". A build job rarely accepts JSON from a stranger.

{{< field-note title="Field note" >}}
On the Laravel and Vue projects I look after, Node mostly compiles the front end, and PHP answers the requests. That makes the Node version easy to forget, because it never appears in a request log. The exception is server-side rendering: if you render pages with a Node process, that process answers HTTP, and it belongs at the top of the list. The question is not which of my projects use Node. It is which Node process reads a body that someone else wrote, and who owns that process.
{{< /field-note >}}

## Why the signal was quiet

The public issue is titled "JSON.parse failure on deeply nested input corrupts the string; later split() returns non-array, then FATAL 'Not a native context'". It was opened on Nov 6 and closed on Dec 17 at 15:26 UTC, 41 days later, with one comment: "Fixed on 26.15.1 and 27.0.0-alpha.0.4.0." The reporter had guessed in the original post that it "may belong upstream in V8". The issue carries no label, and its one comment does not call it a security problem. The critical rating comes from a separate exploit report that Node's notice credits.

Four places could have told you "urgent". I read all four this morning:

| Where | What it says |
|---|---|
| Node's notice | The fix "shipped in Node.js 26.15.1, a regular release, on December 12th", and the full security impact was confirmed after the release was prepared |
| GitHub release object | `v26.15.1` published Dec 17 at 15:17 UTC |
| Release notes page | Dated 2026-12-17, about 200 commit lines. The fix is one of them: "deps: V8: cherry-pick c00d450dc609 (pthier) #68338". The words "security" and "notable" do not appear in the page body I scraped |
| `nodejs.org/dist/index.json` | `v26.15.1` has `security: false`. `v26.15.0` has `security: true` |

![Four places that could have flagged the fix as urgent: the notice, the GitHub release, the release notes and the version index](/img/node-26-json-parse-flaw-check-that-stops-a-build-2.png)

I do not know why the index says `false`. Node's notice explains the order of events: the fix was already in a routine release when the project confirmed what it was. The practical lesson does not depend on the reason. A tool, a cron job or a person that decides "is this urgent" from a release title or a security flag did not see this one coming. A floor in your own repository does not wait for anyone to label anything.

Node's notice also apologises for the timing: "The project does not usually publish security patches on a Thursday or a Friday, nor close to holidays". Today is Friday.

One more separate fact. In the same index, `v22.24.0`, `v24.24.0` and `v26.15.0` are marked `security: true`. That is a separate release from the week before, and I did not read its notes for this post. So treat 26.15.1 as the minimum for line 26 for this flaw, not as the full list of things to check.

## What `lts` means in Docker this morning

On Nov 12 I wrote that a floating tag moves without asking you. Here is today's reading of the Docker Hub tag records, using the amd64 digest of each tag:

| Tag | Index digest (first 12 characters) | Last updated (UTC) |
|---|---|---|
| `lts`, `26`, `latest`, `current`, `26.15.1` | `f7efbd697621` | Dec 17, 23:38 to 23:41 |
| `26.15.0` | `dbb2466ce931` | Dec 9, 17:52 |
| `24` | `2eff7bfe375e` | Dec 9, 17:50 |
| `22` | `a9d1a8d55c02` | Dec 9, 17:48 |

![Docker tags lts, 26, latest, current and 26.15.1 share one image; 24 and 22 are older and not affected](/img/node-26-json-parse-flaw-check-that-stops-a-build-3.png)

Two things follow. First, `node:lts` is Node 26 today. Its digest is the same as `26.15.1`, and the Nov 12 post on this site records that line 26 became LTS on Oct 28. A Dockerfile that says `FROM node:lts` has been on 26 for weeks, and nobody edited it.

Second, the tag record changes when someone pushes the tag. The `lts` tag was last pushed at 23:41 UTC on Dec 17, which is 06:41 in Jakarta this morning. I cannot tell from the page what `lts` pointed to before that push. I can say an image you pulled before then is not guaranteed to be this one, and a base image cached on your build machine from last week is not.

I did not pull any image. The page shows tag records, not what is inside your images.

## From a warning to a gate

My Nov 12 script printed BEHIND and exits with code 1 on a version that is behind. An exit code does nothing unless a job reads it, and a host that prints the same version five weeks later shows nobody did. A check that is not wired to a build is a diary.

Here is the small gate I now use for this flaw. It exits with code 1 on a Node build that the notice names as affected, so a build step fails instead of a person remembering to look. It lives in one file:

```javascript
// refuse-bad-node.cjs: exit 1 on a Node build the Dec 17 notice names as affected.
// Run it as a build step so the build fails, not production.
// ALLOW_BAD_NODE=1 turns the failure into a warning.
const LAST_BAD_27_ALPHA = 3; // 27.0.0-alpha.0.3.0 is affected, 0.4.0 is fixed

function isBad(version) {
  const m = /^v?(\d+)\.(\d+)\.(\d+)(?:-alpha\.0\.(\d+)\.(\d+))?/.exec(version);
  if (!m) return false;
  const [major, minor, patch] = [m[1], m[2], m[3]].map(Number);
  if (major === 27 && m[4] !== undefined) return Number(m[4]) <= LAST_BAD_27_ALPHA;
  if (major !== 26) return false;
  if (minor !== 15) return minor < 15;
  return patch < 1;
}

module.exports = { isBad };

if (require.main === module) {
  if (isBad(process.version)) {
    console.error(`Refusing to continue: Node ${process.version} is below the fix for CVE-2026-143945 (26.15.1).`);
    if (process.env.ALLOW_BAD_NODE !== '1') process.exit(1);
  } else {
    console.log(`Node ${process.version}: not in the affected range named by the Node notice.`);
  }
}
```

I ran it on the same three builds, and the function on nine version strings:

| Input | Result |
|---|---|
| Run on `v26.12.1` | prints "Refusing to continue", exit 1 |
| Run on `v26.15.0` | prints "Refusing to continue", exit 1 |
| Run on `v26.15.1` | prints "not in the affected range", exit 0 |
| `v26.15.0` with `ALLOW_BAD_NODE=1` | prints the warning, exit 0 |
| `isBad` on `v26.9.3`, `v26.15.0`, `v27.0.0-alpha.0.3.0` | true |
| `isBad` on `v26.15.1`, `v26.16.0`, `v24.24.0`, `v22.24.0`, `v25.1.0`, `v27.0.0-alpha.0.4.0` | false |

Put it in two places. In a Dockerfile, as a step that runs on the image you just built:

```dockerfile
FROM node:26-slim
COPY refuse-bad-node.cjs /tmp/refuse-bad-node.cjs
RUN node /tmp/refuse-bad-node.cjs
```

And in CI, as the first step after the one that installs Node: `node tools/refuse-bad-node.cjs`. I did not build this Dockerfile or run that CI step. I ran the script on the three Node builds above, nothing more. One effect to expect: if Docker reuses an old cached base, this build step fails loudly. Rebuild with `docker build --pull --no-cache` and it passes.

Be honest about what this gate knows. It knows one flaw and one line of fixes. It is a template for the habit, not a patch policy. The `node_fix_floor.py` script in [Node.js Security Fixes Are Out: Is Every Place You Run Node Past the Fix?](/blog/node-patch-day-where-your-version-lives/) has floors from Nov 11, and its line 26 floor is now stale. That post also has the longer walk through the five places a Node version hides and a scanner that reads files, which I will not repeat here.

`ALLOW_BAD_NODE=1` exists because a hard failure at 3 a.m. needs an escape. Its price is that someone will set it and forget. If you add it, write the date next to it.

## What I did and did not verify

I read Node's notice, Aikido's write-up, the Node 26.15.1 release notes page, `nodejs.org/dist/index.json`, the Docker Hub tag records for 13 tags, and the public GitHub issue with its one comment, all on Dec 18 around 08:00 Jakarta time. I ran the reproducer three times on each of three Node builds in throwaway processes, and I ran the gate script on those builds.

I did not run an exploit. I did not pull a Docker image or build one. I did not test any web framework's body parser. I did not open the Dec 9 security notes. The statement that the Docker tag `lts` equals Node 26 rests on identical digests across the records, not on running the image. And my agent host still runs `v26.12.1`: I did not change a system Node while writing this, because that machine is not mine alone to restart. That is the point of this post.

## What you should do Monday morning

Do steps 1 to 3 today if you can. They take one sitting.

1. **Find out if you run line 26 at all.** `node --version` on each machine where a person, a CI job or an agent runs commands. Node 22 and 24 are not affected by this flaw, per the notice.
2. **Run the three-line check in a throwaway process** on each Node 26 build you find. `false 3` means the build is affected. Do not run it inside a live service.
3. **Upgrade line 26 to 26.15.1 or later**, then restart every Node process, including long-running services and containers built from older base images. That restart instruction is Node's.
4. **Rebuild images with `--pull --no-cache`.** Remember that `node:lts` is 26 today, and that its tag was last pushed at 06:41 Jakarta time this morning.
5. **Add the gate** (`refuse-bad-node.cjs`) to your Dockerfile and to the first step of CI, so the next floor is a build failure, not a post.
6. **Look at who writes the JSON** each Node 26 process reads: users, webhooks, tools, model output. Start with the ones facing strangers. That order is my reading, not Node's.
7. **Write one name and one date** next to any machine whose check has said BEHIND for more than a week. I owe that line to my own agent host.

If you want the larger picture of where this fits, start at [/start-here/](/start-here/). The same "who owns the restart" question appears in [PHP's critical release night](/blog/php-security-release-tonight-restart-proof/), the Laravel and Vue maintenance notes live under [/laravel-vue-saas/](/laravel-vue-saas/), and the checks I keep are collected on [/developer-tools/](/developer-tools/).

## Further reading

{{< source href="https://nodejs.org/en/blog/vulnerability/december-2026-json-parse-vulnerability" label="Node.js: Node.js 26.15.1 fixes a critical vulnerability in JSON.parse" >}}

{{< source href="https://www.aikido.dev/blog/nodejs-json-parse-rce-cve-2026-143945" label="Aikido: Critical Node.js JSON.parse() RCE (CVE-2026-143945)" >}}

{{< source href="https://github.com/nodejs/node/issues/67287" label="nodejs/node issue 67287: the public report and its reproducer" >}}

{{< source href="https://nodejs.org/en/blog/release/v26.15.1" label="Node.js 26.15.1 (LTS) release notes" >}}
