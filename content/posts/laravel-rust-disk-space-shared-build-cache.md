---
title: "Laravel Rust Filled 3.1 GB With an App I Barely Touched. The Docs' Space-Saving Tip Can Run the Wrong Code"
date: 2026-12-28T07:00:00+07:00
draft: false
slug: "laravel-rust-disk-space-shared-build-cache"
description: "I measured where a new Laravel Rust app puts its gigabytes, then tested the shared build cache the docs recommend. Two checkouts shared it, and one ran the other's routes with no warning."
topics: ["laravel"]
tags: ["laravel", "laravel-rust", "rust", "cargo", "disk-space", "git-worktree", "coding-agents"]
cover: /covers/laravel-rust-disk-space-shared-build-cache.png
seo:
  primaryQuery: "laravel rust target folder size"
  secondaryQueries:
    - "laravel rust shared build cache build-dir"
    - "cargo clean deletes shared build cache all apps"
    - "cargo git worktree runs wrong binary"
---

A new Laravel app in PHP takes 78 MB on my server. I made a new Laravel Rust app next to it this morning, wrote no features, built its tests, its lint check and a release once each, and its build folder reached 3.1 GB. The source code of the whole project is less than 1 MB.

I am not the first to notice. A [post on X this weekend](https://x.com/PovilasKorop/status/2137115095603798326) compared one real project built twice, 230 MB in PHP and 10 GB in Rust, and 56 people had replied by this morning. The number is a surprise if you come from Composer. It is also mostly harmless, because nearly all of it is output your computer can make again.

The part that is not harmless is a fix the docs offer. The Laravel Rust docs describe one shared build folder for all your apps. It saves a lot of space. I set it up the way the docs show it, with two checkouts of one app, and the main checkout started serving a route that does not exist in its own source code. The build said `Finished`. There was no warning.

So the question is not only "how do I get my disk back". It is "which of these gigabytes are safe to share".

<!--more-->

{{< note type="note" title="Written Dec 28 at about 09:00 Jakarta time" >}}
Everything marked "I ran" happened today on a small Linux server with 2 CPU cores, Rust and Cargo 1.101.0, Laravel CLI 0.5.5 and `laravel-rust` 0.7. The 230 MB and 10 GB figures are the other author's measurement, not mine. Laravel Rust is a beta that has existed for four weeks, so check your own version before you copy my numbers.
{{< /note >}}

## Where the gigabytes are

PHP downloads your packages as source code and runs them. Rust downloads the source code too, then turns every package into machine code on your computer before your app can start. The results go into a folder called `target/`. Laravel Rust's starter app pulls in a few hundred packages, so there is a lot to turn into machine code.

I created the app with the official command and measured after each normal step.

```bash
laravel new app-one --rust
cd app-one
du -sh target
```

| After this step | Size of `target/` |
| --- | --- |
| `laravel new` and first build | 1.4 GB |
| Five small edits, each with a build | 1.4 GB |
| `cargo test --no-run` | 1.8 GB |
| `cargo clippy --all-targets` | 2.0 GB |
| `cargo build --release` | 3.1 GB |

The first command took 5 minutes and 20 seconds on this 2-core server, and the release build took 12 and a half minutes. A normal laptop has more cores and will be quicker.

![Bar chart of the build folder after each step, from 1.4 GB after the first build to 3.1 GB after a release build.](/img/laravel-rust-disk-space-shared-build-cache-1.png)

Three things in that table are worth knowing before you delete anything.

**Your dependencies are the big block.** I removed only my own app's output and left the packages, and 1.2 GB stayed. That part does not grow while you write features. It grows when you update Rust, change package versions, or switch features on and off, because the old results stay next to the new ones.

**Each kind of build keeps its own copy.** The test build, the lint check (`clippy`) and the release build do not fully reuse the everyday build. The docs list tests and clippy as commands to run before a pull request, so a careful developer ends up with all of them.

**Editing is cheap.** Five edits added nothing I could measure in this small app. If your folder keeps growing, look at updates and test files before you blame your typing.

There is more outside the project. The downloaded packages in `~/.cargo/registry` took 408 MB and the Rust toolchain took 582 MB. Those two are shared by every Rust project on the machine, and that sharing is safe.

## Each test file is a full program

This was the surprise I would tell a teammate about first. The starter app has two test files in `tests/`. One of them is nine lines long. Compiled, it is a 126 MB program.

Cargo builds every file directly inside `tests/` as its own program, and each program carries its own copy of the framework. If you come from PHP, nothing prepares you for that. I copied the nine-line file to see what one more costs. (The lint results from the first table are still in the folder here, so look at the differences, not the totals.)

| Test files in `tests/` | Size of `target/debug/` |
| --- | --- |
| No tests built | 1,594 MB |
| 2 files (the starter) | 2,037 MB |
| 3 files | 2,166 MB |
| 4 files | 2,294 MB |
| The same 4 files as one program | 1,922 MB |

Each extra file added about 130 MB. The last row is the fix: the same four files, 372 MB less. [Cargo's own docs](https://doc.rust-lang.org/cargo/reference/cargo-targets.html#integration-tests) suggest this for projects with many test files. Move the files into a folder and give that folder one `main.rs` that lists them:

```rust
// tests/all/main.rs
mod api;
mod welcome;
mod third;
mod fourth;
```

The tests themselves do not change. `cargo test` still found all four. (They need a Postgres database to pass, and this server has none, so I checked that they are found and started, not that they pass.) You lose the option to build one file alone, but a name filter such as `cargo test welcome` still works. The saving grows with the app: thirty test programs of this size are about 3.7 GB.

![Two layouts. Four test files make four programs of about 126 MB each. One folder with a main.rs makes one program.](/img/laravel-rust-disk-space-shared-build-cache-2.png)

## The tip in the docs, and what it does

Now the shared folder. The [Laravel Rust development guide](https://laravel.com/rust/docs/development#the-shared-build-cache) has a section on disk space, and most of it is good. It says every new app comes with this file:

```toml
# .cargo/config.toml
[build]
build-dir = "{cargo-cache-home}/build/laravel-rust"
```

The idea is simple. Every app keeps its compiled packages in one place, so the second app does not compile them again. The guide recommends it for branches too:

> When you create a second Laravel application, or check out a new Git worktree for a feature branch, Cargo reuses the dependencies it already compiled.

I opened that file in the app I had just created. The line is not there. The starter app used to have it, and [pull request #176](https://github.com/laravel/rust/pull/176) removed it on Dec 7. The guide still described the old setup when I read it this morning.

The reason for the removal is in the pull request:

> The result is a binary built from another checkout's source, with no warning.

A Git worktree is a second folder for the same repository, so you can have two branches open at once. Coding agents use them all the time, because each agent gets its own folder. With one shared build folder, Cargo recognises your app by its package name and its place inside the project. It does not look at which folder on your disk it came from. Two worktrees of one app look like the same app.

## I ran it on a real Laravel Rust app

The pull request shows the problem with a tiny program. I wanted to see it with Laravel. I took my new app, added the shared `build-dir` line, committed, and made a second worktree called `feature`. (My shared folder was a scratch folder, not `~/.cargo`, and I filled it with the first app's build output to skip another five-minute compile.) In `feature` only, I added one route:

```rust
// src/routes/web.rs, in the feature worktree only
route.get("/only-in-feature", async || "feature");
```

Then I built `feature`, went back to the main folder, and built that.

```bash
cd ../feature && cargo build
#    Compiling app-one v0.1.0 (.../real/feature)
#     Finished `dev` profile [unoptimized + debuginfo] target(s) in 3.93s

cd ../main && cargo build
#     Finished `dev` profile [unoptimized + debuginfo] target(s) in 0.29s

grep -c only-in-feature src/routes/web.rs
# 0
./target/debug/app-one route:list | grep -c only-in-feature
# 1
```

Read the last two results together. The main folder's source has no such route. The program built in the main folder has it. Cargo looked at the shared folder, saw a finished build of `app-one` that was newer than my files, and handed it over.

![Two worktrees point at one shared build folder. Feature compiles, main prints Finished, and main runs the feature code.](/img/laravel-rust-disk-space-shared-build-cache-3.png)

This is worse than a build error, because every sign is green. Think of an agent that fixes a bug in one worktree while another agent works in the next one. The tests pass. They passed against the other agent's code.

{{< field-note title="Field note" >}}
In a Laravel SaaS on PHP, "which code is running" is rarely a question, because PHP reads the files in the folder you are standing in. A compiled app breaks that habit. The program and the source are two different things, and something has to connect them. If several agents work side by side, treat a shared build folder like a shared database: fine when it is planned, a source of very strange afternoons when nobody knows it is there. The question is not whether the cache is fast. It is whether a teammate can tell, at five in the afternoon, whose code just passed the tests.
{{< /field-note >}}

## Who has this setting today

I checked the starter app's file at several release tags, and one more official starter.

| Where | Shared line present? |
| --- | --- |
| Starter app 0.1.0 (Nov 29) and 0.2.0 (Dec 4) | Yes |
| Starter app 0.3.0 (Dec 8) and 0.7.0 (Dec 27) | No |
| `laravel/laravel-rust-flux-react`, read today | Yes |
| Any app where someone followed the guide by hand | Yes |

Updating the framework does not fix an old app. The setting lives in your own repository, so it stays until you change it. If you tried Laravel Rust in its first week, look at your file.

Two separate apps are a smaller risk than two worktrees. The current Laravel CLI writes your app's name into `Cargo.toml`, and in my test two small programs with different names did not mix. Two programs with the same name did: I ran `shop` and it printed `I am BLOG`. If you start a new app by copying an old one, rename the package.

This is also not a Laravel bug at the root. The [Cargo issue](https://github.com/rust-lang/cargo/issues/12516) about it has been open since August 2023, and any Rust project with a shared build folder can hit it.

## Find it on your machine

This script lists every build folder with its size, then checks for the shared setting. It reads files and deletes nothing.

```bash
#!/usr/bin/env bash
# usage: ./rust-disk-check.sh ~/Code
root="${1:-.}"; shared=0

echo "Build folders:"
find "$root" -name node_modules -prune -o -path '*/target/CACHEDIR.TAG' -print |
  while read -r tag; do du -sh "$(dirname "$tag")"; done

echo "Shared build-dir settings:"
while read -r file; do
  line=$(grep -E '^[[:space:]]*build-dir' "$file") || continue
  case "$line" in
    *workspace-path-hash*) echo "ok      $file" ;;
    *) echo "SHARED  $file"; shared=1 ;;
  esac
done < <(find "$root" -name node_modules -prune -o -path '*/.cargo/config*.toml' -print)

exit $shared
```

I ran it on a folder with three sample projects: today's default, the old default, and a fixed one. Today's default has no such line, so it only shows up in the first list. The last line is the exit code.

```text
Build folders:
2.9M	demo/fixed/target
2.9M	demo/old/target
2.9M	demo/fresh/target
Shared build-dir settings:
ok      demo/fixed/.cargo/config.toml
SHARED  demo/old/.cargo/config.toml
exit=1
```

After I removed the old one, it ended with `exit=0`, so you can use it as a check in a script. It does not look at your personal `~/.cargo/config.toml` unless that is inside the folder you pass, and it does not see a `CARGO_BUILD_BUILD_DIR` variable. Check those two by hand.

## Fix it, then clean

The simplest fix is to delete the `[build]` block and the `build-dir` line. That is what a new app has today. Each app then keeps everything in its own `target/`, and deleting the project deletes its build output too.

If you want the build output to stay outside the project, give each folder its own place. Cargo can put a code for the folder path into the setting:

```toml
# .cargo/config.toml
[build]
build-dir = "{cargo-cache-home}/build/laravel-rust/{workspace-path-hash}"
```

I put this line in the main worktree and built again. Cargo compiled the app this time, and the extra route was gone. Know the trade before you choose it: this saves no space, because every folder gets its own copy, and the copy stays in `~/.cargo` after you delete the worktree. The automated [review on the pull request](https://github.com/laravel/rust/pull/176) points that out too. With many agents it adds up: one [report on the Cargo tracker](https://github.com/rust-lang/cargo/issues/16804) lists five worktrees at 5.9 to 28 GB each.

Now the cleaning. Look first, every time:

```bash
cargo clean --dry-run              # shows the total, deletes nothing
cargo clean --release              # only the release build
cargo clean --workspace            # your own app, keeps the packages
cargo clean                        # everything
```

On my app, the dry run reported 3.1 GB for everything, 1.1 GB for the release build, and 1.0 GB for my own app alone. The release build is the first one I would remove. You rarely need it on a laptop, and the docs say the same: let your build server make it.

{{< note type="warning" title="If the shared line is still there, plain cargo clean is not local" >}}
With a shared `build-dir`, `cargo clean` in one app deletes the compiled packages of every app that uses the folder. The Laravel guide warns about this, and I saw it with two small programs: I cleaned `shop`, and `blog` had to compile again. You lose time, not code. On a 2-core machine that is about five minutes per app.
{{< /note >}}

## Is Rust worth the disk?

Disk is the cheap part of this. A few gigabytes per project is normal in Rust. In the Rust team's own [2025 survey](https://blog.rust-lang.org/inside-rust/2026/08/18/reducing-target-dir-size-on-nightly/), disk use was the second most reported problem, right after build speed. The same post describes work to shrink the folder. With the everyday settings that experiment saves about 5 to 8 percent, so do not wait for it.

What you get back is a compiler that refuses many mistakes before the app starts. That is a real benefit when an agent writes the code. What it costs is a new habit: the program is a separate thing from the source, and you need to know where it came from.

For a small internal tool that works well in PHP, 78 MB and no build step is still a very good deal. I would not move an app for the benchmark numbers alone.

## What I did and did not check

I checked, by running it:

- the sizes in both tables, on one new app with no features added
- the wrong route in the main worktree, on that same app
- that `{workspace-path-hash}` fixes it
- that plain `cargo clean` empties a shared folder for other projects
- the script above, with one bad and two good projects

I did not check:

- the starter's tests passing, because there is no Postgres on this server
- macOS or Windows. The pull request reports the same mix-up on macOS.
- a large app. The 10 GB figure belongs to the author on X.
- `sccache`, a separate tool that [Cargo's docs](https://doc.rust-lang.org/cargo/reference/build-cache.html#shared-cache) name for sharing compiled packages between projects. If you want sharing, read about that one before you bring back a shared `build-dir`.

## What you should do Monday morning

1. Run `du -sh target` in each Rust project. Write down the number so you know what normal looks like.
2. Open `.cargo/config.toml`. If `build-dir` ends in `laravel-rust`, delete the line.
3. Run `cargo clean` once after that change, then build. The old shared folder in `~/.cargo/build/laravel-rust` is still on your disk. Delete it when no project points at it.
4. Move your test files into `tests/all/` with one `main.rs`.
5. Run `cargo clean --release` if you built a release on your laptop.
6. If agents work in several worktrees, add the script to your setup step. I keep more checks like this in [AI agent operations](/ai-agent-operations/), and the [post on parallel agents sharing one checkout](/blog/parallel-ai-agents-on-a-shared-checkout-the-lease-contract-you-need/) covers the same problem for source files.
7. Tell your team one sentence: "Finished" means a program exists, not that it was built from your code.

If you are still deciding between the PHP and Rust versions, the [Laravel and Vue notes](/laravel-vue-saas/) are the better place to start, and the [developer tools page](/developer-tools/) lists the other build checks I use.

## Further reading

{{< source href="https://laravel.com/rust/docs/development" label="Laravel Rust docs: Development, with the disk space section" >}}

{{< source href="https://github.com/laravel/rust/pull/176" label="laravel/rust PR #176: Give each checkout its own build directory" >}}

{{< source href="https://doc.rust-lang.org/cargo/reference/build-cache.html" label="The Cargo Book: Build cache" >}}

{{< source href="https://doc.rust-lang.org/cargo/commands/cargo-clean.html" label="The Cargo Book: cargo clean" >}}
