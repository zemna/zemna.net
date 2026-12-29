---
title: "ubuntu-latest Is Now Ubuntu 26.04: What Changed and How to Pin"
date: 2026-09-19T07:00:00+07:00
lastmod: 2026-12-29T13:00:00+07:00
draft: false
slug: "ubuntu-latest-is-not-a-tested-runner-image"
description: "GitHub Actions moved ubuntu-latest from Ubuntu 24.04 to 26.04. Here are the new PHP, Node, Python, Java and database versions, and how to pin 24.04."
answer: "Yes, `ubuntu-latest` on GitHub Actions now means Ubuntu 26.04. GitHub started moving it on October 19, 2026 and closed the migration notice on December 22. The defaults jumped: PHP 8.3 to 8.5, Node 22 to 24, Python 3.12 to 3.14, Java 17 to 25, PostgreSQL 16 to 18. If your build broke, set `runs-on: ubuntu-24.04` to get the old image back while you fix it."
topics: ["devops"]
tags: ["github-actions", "ubuntu-latest", "ci", "runner-images", "php", "nodejs"]
cover: /covers/ubuntu-latest-is-not-a-tested-runner-image.png
seo:
  primaryQuery: "github actions ubuntu-latest version"
  secondaryQueries:
    - "ubuntu-latest ubuntu 26.04"
    - "ubuntu-latest vs ubuntu-24.04"
    - "github actions pin ubuntu version"
---

Your GitHub Actions build was green for months. Nobody changed the workflow. Then it failed on a PHP extension, a Python package or a missing command.

If the file says `runs-on: ubuntu-latest`, look there first. That label is a pointer, and GitHub moved it to a new operating system in October and November 2026.

<!--more-->

## Which Ubuntu version is ubuntu-latest?

Ubuntu 26.04, on the standard x64 runners. GitHub announced the move on September 17, 2026, started rolling it out on October 19 and planned to finish by November 19. The announcement was closed on December 22, and the image list in GitHub's `runner-images` repository now shows `ubuntu-latest` next to Ubuntu 26.04. [Source: https://github.com/actions/runner-images/issues/14748] [Source: https://github.com/actions/runner-images]

One exception to know about: a report from December 10, still open today, says GitHub's paid larger runners were still giving 24.04 for `ubuntu-latest`. [Source: https://github.com/actions/runner-images/issues/15505]

Do not trust a table for your own job. Ask the runner:

```yaml
- run: |
    . /etc/os-release && echo "$PRETTY_NAME"
    php -v | head -1
    node -v
    python3 --version
```

## What changed between ubuntu-24.04 and ubuntu-26.04?

I compared the two software lists GitHub publishes, read on December 29, 2026. These are the versions you get when you do not install your own.

| Tool | ubuntu-24.04 | ubuntu-26.04 |
|---|---|---|
| PHP | 8.3.6 | 8.5.4 |
| Node.js | 22.23.5 | 24.24.0 |
| Python | 3.12.3 | 3.14.4 |
| Java (default) | 17 | 25 |
| Ruby | 3.2.3 | 3.3.8 |
| PostgreSQL | 16.16 | 18.7 |
| MySQL | 8.0.46 | 8.4.13 |
| Docker | 28.0.4 | 29.4.2 |
| Docker Compose | 2.38.2 | 5.1.3 |
| OpenSSL | 3.0.13 | 3.5.5 |

[Source: https://github.com/actions/runner-images/blob/main/images/ubuntu/Ubuntu2404-Readme.md] [Source: https://github.com/actions/runner-images/blob/main/images/ubuntu/Ubuntu2604-Readme.md]

Some tools are no longer on the list at all. In 24.04 but not in 26.04: Fastlane, Julia, Lerna, MediaInfo, Mercurial, Miniconda, Newman, Parcel, Pulumi and Sphinx search. A `command not found` for one of these is not your bug. Add an install step.

## How do you pin Ubuntu 24.04?

Change one line:

```yaml
jobs:
  test:
    runs-on: ubuntu-24.04
```

That is GitHub's own advice when the new image breaks you. It buys time, not forever: old images are retired too. Ubuntu 22.04 images are already being phased out and lose support in April 2027. [Source: https://github.com/actions/runner-images/issues/14254]

## How do you stop this from breaking the next build?

Ask for the versions you need instead of taking what the image has. For a Laravel and Vue app:

```yaml
jobs:
  test:
    runs-on: ubuntu-26.04
    steps:
      - uses: actions/checkout@v7
      - uses: shivammathur/setup-php@v2
        with:
          php-version: '8.4'
          extensions: pdo_pgsql, gd, intl
      - uses: actions/setup-node@v7
        with:
          node-version: '22'
```

Now the operating system can change and your PHP and Node stay where you put them. Do the same for the database: run PostgreSQL as a service container with a version tag that matches production, not the copy that happens to be on the runner.

## Should you use ubuntu-latest or a fixed version?

| Your job | Use | Why |
|---|---|---|
| Deploys to production | A fixed label | It should change when you decide, in a pull request |
| Tests with `setup-php` and `setup-node` | Either one | Your versions are already fixed |
| Builds native packages | A fixed label | Compilers and system libraries change with the image |
| Small helper jobs, such as labels or notices | `ubuntu-latest` | Nothing important to break, and no upkeep |

{{< field-note title="Field note" >}}
The word "latest" looks like a version, and it is easy to read a green check as "tested on the new image". It only means the job passed on whatever the label pointed to that day. When a build breaks and nobody touched the code, compare the `Runner Image` lines at the top of the last green log and the first red one. That takes a minute and tells you whether the image moved.
{{< /field-note >}}

## What you should do Monday morning

1. List every label you use: `grep -rn "runs-on" .github/workflows/`.
2. For each `ubuntu-latest` job that deploys or builds packages, change it to `ubuntu-26.04` or `ubuntu-24.04`.
3. Add `setup-php` and `setup-node` with a version where a job uses the runner's own copy.
4. If you pinned 24.04 to get green again, open a ticket now to move to 26.04, with one job that already runs on it.

## Further reading

- [GitHub changelog: Ubuntu 26 is generally available](https://github.blog/changelog/2026-09-17-ubuntu-26-generally-available-and-latest-migration/)
- [A pnpm install that fails once and passes on re-run](/blog/pnpm-frozen-install-fails-once-passes-on-rerun/)
- [PostgreSQL 14 end of life: check your version](/blog/postgresql-14-end-of-life-one-query/)
- [Developer tools notes](/developer-tools/)
