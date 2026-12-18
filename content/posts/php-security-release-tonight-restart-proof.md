---
title: "PHP Says a Critical Fix Lands at 21:00 Tonight, Jakarta Time. Prepare Now, Then Prove the Restart Worked"
date: 2026-12-17T07:00:00+07:00
lastmod: 2026-12-18T08:30:00+07:00
draft: false
slug: "php-security-release-tonight-restart-proof"
description: "php.net schedules critical security releases for 14:00 to 14:30 UTC today, 21:00 in Jakarta. What the notice says, a ten-minute prep list, a watcher script, and a check that proves your PHP processes really restarted."
topics: ["devops"]
tags: ["php", "security-releases", "php-fpm", "patch-management", "linux", "laravel", "end-of-life"]
cover: /covers/php-security-release-tonight-restart-proof.png
seo:
  primaryQuery: "PHP security release December 17 2026"
  secondaryQueries:
    - "how to check php-fpm restarted after update"
    - "php-fpm binary deleted after upgrade still running old version"
    - "PHP 8.2 end of life December 31 2026"
---

At 21:05 on a patch night, the notice says "critical", your phone buzzes, and three people ask the same thing in the team chat: "Are we on it yet?" Nobody knows. The person who built the server is asleep, `php -v` on your laptop answers for your laptop, and the real question, "does the process that serves our customers run the fixed code?", has no one-line answer.

You can fix that at 08:00 in the morning, with no pressure, and the fix is small.

php.net announced on Dec 16 that critical security releases for every supported PHP line are scheduled for **today, between 14:00 and 14:30 UTC**. In Jakarta that is **21:00 to 21:30**. I wrote this post before the release, so I do not know the fixed version numbers. I do know what you can prepare now, and I can show you a check that most patch checklists skip: proving that the processes actually restarted.

<!--more-->

The experience-based judgment I keep coming back to: the question is not whether you installed the patch, it is whether the process that answers your customers is running it.

{{< note type="success" title="Update on Dec 18: the release is out" >}}
php.net's news item, dated 17 Dec 2026 and read live on Dec 18 at about 08:00 Jakarta time, says: "The PHP development team announces the immediate availability of PHP 8.2.37, PHP 8.3.38, PHP 8.4.29, PHP 8.5.14, and PHP 8.6.1. These are security releases." It asks all 8.2 to 8.6 users "to upgrade". The news item itself lists no CVE numbers or severity ratings; those are on the advisories page and in each version's changelog. The php-src [security advisories page](https://github.com/php/php-src/security/advisories) now lists advisories published Dec 17, with severity labels from Critical to Moderate. I have not yet read each advisory page, so I do not state here which setups the Critical ones need. Read the ones for the features you use, then do the restart proof below.

The Docker Official Image tags for the new versions exist: `8.5.14-fpm`, `8.4.29-fpm`, `8.3.38-fpm` and `8.2.37-fpm` were last pushed between 16:15 and 21:57 UTC on Dec 17, which is 23:15 on Dec 17 to 04:57 on Dec 18 in Jakarta. A tag record shows a push time, not what is inside your image, and I pulled none. Rebuild with a fresh pull, then check the version inside the running container.
{{< /note >}}

{{< note type="note" title="Written Dec 17 at 08:00 Jakarta time, before the release" >}}
Everything about the release below comes from php.net as I read it this morning. The two scripts are tested, and the test output is real. The fixed version numbers do not exist yet, so none appear here. Read [the November post](/blog/php-critical-release-tonight-four-checks/) for what a release looks like once the advisories are out.
{{< /note >}}

## What php.net actually said

The news item is dated Dec 16, 2026, and I read it live on php.net's [News Archive](https://www.php.net/archive/2026.php). Its core, in its own words:

> "The PHP security team announces upcoming security releases scheduled for Thursday, 17 December 2026, between 14:00 and 14:30 UTC."
>
> "The highest severity is **CRITICAL**."
>
> "The issues rated CRITICAL require either non-default configuration or uncommon setups."
>
> "Technical details and fixed version numbers will be published alongside the releases."

That is the whole notice. Here is what it gives you, and what it does not:

| Question | Answer from the notice |
|---|---|
| When? | Today, 14:00 to 14:30 UTC |
| Which PHP lines? | "All supported PHP versions", which php.net lists as 8.2, 8.3, 8.4, 8.5 and 8.6 |
| How bad is the worst one? | CRITICAL |
| Does a default install have the problem? | The CRITICAL ones need "non-default configuration or uncommon setups" |
| Fixed version numbers? | Not published yet |
| CVE numbers? | Not published yet |
| Is anyone exploiting it? | The notice does not say, either way |

Read the last three rows twice. "Not published yet" is not "safe" and not "dangerous". It is a gap, and nobody can fill it before 21:00 Jakarta time. Anyone who names the fixed versions this morning is guessing.

## The clock, in your time zone

The window is given in UTC. I converted it with Python's time zone database:

| Place | Window opens | Window closes |
|---|---|---|
| Jakarta | Thu 21:00 | Thu 21:30 |
| Sydney | Fri 01:00 | Fri 01:30 |
| London | Thu 14:00 | Thu 14:30 |
| Berlin | Thu 15:00 | Thu 15:30 |
| New York | Thu 09:00 | Thu 09:30 |

The window is when the releases are scheduled to appear, not a promise about when the advisories are readable. Last month the release was live at about 21:05 Jakarta time, and the advisories in the php-src repository were published between 14:05 and 14:09 UTC.

![Two rows. The top row shows the day in Jakarta time from 08:00 to 22:00 with the release window marked 21:00 to 21:30. The bottom row shows the same window as 14:00 to 14:30 UTC.](/img/php-security-release-tonight-restart-proof-1.png)

## What the last two months suggest, and what they do not

php.net runs the same routine each month: a notice the day before, the release the next day, advisories the same day. I counted the published advisories in the php-src repository through the GitHub API, grouped by the day they were published:

| Month | Notice on php.net | Release | Advisories published that day |
|---|---|---|---|
| Oct 2026 | Oct 20 | Oct 21 | 2 critical |
| Nov 2026 | Nov 18 | Nov 19 | 7 critical, 4 high, 6 medium |
| Dec 2026 | Dec 16 | Dec 17 (today) | not published yet |

Two observations, and one thing I will not claim.

**The wording repeats.** I put the Nov 18 notice next to today's. Both say the highest severity is CRITICAL, and both say the CRITICAL issues "require either non-default configuration or uncommon setups". That sentence is the project's standing way of describing a critical release, not news about December.

**Last month's critical items each named a condition.** I read all seven in November: a front end that keeps connections to PHP open, an upload-progress setting, a particular session handler, a non-default debugging setting. So the first job on the night is reading your own configuration against the conditions, not panicking at the word "critical".

**What I will not claim:** that December looks like November. Two data points are a pattern for scheduling, not a forecast for severity.

## Before 21:00: five things that take ten minutes

You cannot patch before the fix exists. You can make sure that when it exists, the patch takes ten minutes instead of two hours.

1. **Know where PHP runs.** Your terminal's `php -v` answers for the command line only. The web PHP, the queue workers, the scheduler and each container can each be a different program. My [November post](/blog/php-critical-release-tonight-four-checks/) has a script that lists them.
2. **Write the restart command next to each line.** Not "restart PHP", the exact command: `systemctl restart php8.4-fpm`, `docker compose up -d --force-recreate web`, whatever your platform uses. On patch night, nobody should be looking that up.
3. **Write down what you run today, so you can go back.** The installed package version, the Docker image tag, or the build you copied from php.net. A rollback target you wrote at 08:00 is worth more than one you remember at 21:40.
4. **Pick a person and freeze unrelated deploys.** One owner for the patch, and no application deploy in the hour around it. If something breaks at 21:45, you want one change to blame. This is my rule, not php.net's.
5. **Set a watcher**, so you stop refreshing a web page. The next section has one.

## A watcher that tells you when php.net changes

php.net publishes the current version of each branch as JSON at `https://www.php.net/releases/active.php`. The script below compares it with what it saw last time and tells you which branches changed. It does not guess at severity. It only says "this changed"; you read the announcement.

```python {linenos=inline}
#!/usr/bin/env python3
"""php-release-watch.py: tell me when php.net lists a new PHP version.

Exit code: 0 = a branch has a new version, 1 = nothing new, 2 = could not read php.net.
The first run only saves a baseline.
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from pathlib import Path

DEFAULT_URL = "https://www.php.net/releases/active.php"


def fetch(url: str) -> dict[str, dict[str, str]]:
    req = urllib.request.Request(url, headers={"User-Agent": "php-release-watch/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        raw = json.load(resp)
    found: dict[str, dict[str, str]] = {}
    for branches in raw.values():          # {"8": {"8.4": {...}, "8.5": {...}}}
        for branch, info in branches.items():
            found[branch] = {"version": info["version"], "date": info.get("date", "?")}
    if not found:
        raise ValueError("php.net answered, but no branch was listed")
    return found


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", default="php-release-state.json")
    ap.add_argument("--url", default=DEFAULT_URL)
    args = ap.parse_args()

    try:
        now = fetch(args.url)
    except Exception as exc:               # network, JSON, missing keys
        print(f"ERROR  could not read {args.url}: {exc}")
        return 2

    state = Path(args.state)
    if not state.exists():
        state.write_text(json.dumps(now, indent=2, sort_keys=True))
        print("BASELINE saved:", ", ".join(f"{b}={v['version']}" for b, v in sorted(now.items())))
        return 1

    before = json.loads(state.read_text())
    changed = [
        (b, before.get(b, {}).get("version", "none"), v["version"], v["date"])
        for b, v in sorted(now.items())
        if v["version"] != before.get(b, {}).get("version")
    ]
    if not changed:
        print("no change:", ", ".join(f"{b}={v['version']}" for b, v in sorted(now.items())))
        return 1

    for branch, old, new, date in changed:
        print(f"NEW  {branch}: {old} -> {new}  (php.net date: {date})")
    print("Next: read the announcement and the advisories for YOUR branch before you patch.")
    state.write_text(json.dumps(now, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

I ran it four ways. The first two runs read the real php.net. For the third, I edited two version numbers in a copy of the JSON by hand. Those numbers, 8.2.37 and 8.4.29, are **invented for the test**. They are not real releases.

```text
$ python3 php-release-watch.py --state st.json
BASELINE saved: 8.2=8.2.36, 8.3=8.3.37, 8.4=8.4.28, 8.5=8.5.13, 8.6=8.6.0
exit=1
$ python3 php-release-watch.py --state st.json
no change: 8.2=8.2.36, 8.3=8.3.37, 8.4=8.4.28, 8.5=8.5.13, 8.6=8.6.0
exit=1
$ python3 php-release-watch.py --state st.json --url file:///.../fake-active.json
NEW  8.2: 8.2.36 -> 8.2.37  (php.net date: 17 Dec 2026)
NEW  8.4: 8.4.28 -> 8.4.29  (php.net date: 17 Dec 2026)
Next: read the announcement and the advisories for YOUR branch before you patch.
exit=0
$ python3 php-release-watch.py --state st.json --url http://127.0.0.1:9/nope
ERROR  could not read http://127.0.0.1:9/nope: <urlopen error [Errno 111] Connection refused>
exit=2
```

Exit 0 means "something is new", exit 1 means "nothing new", and exit 2 means "I could not read php.net". Exit 2 is deliberately not 1: a broken watcher that says "nothing new" is how you miss the release. To wait for it:

```bash
# Check every two minutes until a new version shows up, then stop.
until python3 php-release-watch.py --state ~/.php-release-state.json; do sleep 120; done
```

Run the first command once today, before the window, so the baseline holds the versions that php.net lists now: 8.2.36, 8.3.37, 8.4.28, 8.5.13 and 8.6.0, all dated Nov 19. If you start it after the release, the first run saves the new versions as the baseline and tells you nothing.

## At 21:00: read in this order

When the watcher prints, do not patch from a screenshot or a social post. Work in this order:

1. **php.net's announcement.** It lists the fixed version for each branch. Copy the number for your branch by hand.
2. **The advisories for your branch.** Each names its conditions. Hold them against your real configuration: which front end sits in front of PHP, which session handler is set, which debug settings are on for the *web* PHP.
3. **Your package source.** If you install from a Linux distribution, the fix can arrive under an older-looking number, because vendors often back-port a fix and keep the version number. If you build a Docker image, nothing changes until you rebuild.
4. **Then patch, restart, and prove it.** The next section is the proof.

My November post has the scripts for steps 2 and 3.

## After you patch: prove the restart

Here is the failure this section prevents. You run the package upgrade. The files on disk are the fixed version, and `php -v` prints the fixed version. But the PHP-FPM process that has been running for 40 days is still the old program, because a running process keeps the code it started with. Nothing in the upgrade output tells you that.

Linux can tell you, because of how package managers usually replace a file: they write the new file and rename it over the old one. The old file is unlinked, but the running process still holds it open. The kernel then reports the process's program as `... (deleted)`. You can read that for any process:

```bash
readlink /proc/<pid>/exe
```

A process that started from the current file prints a plain path. A process still running the replaced file prints the path with ` (deleted)` at the end. The same applies to the PHP libraries and extensions a process has loaded; `/proc/<pid>/maps` lists them, and a replaced one is marked `(deleted)` too.

The script below applies this to every PHP-like process. It prints one line per process and says STALE when the program or a PHP library underneath was replaced.

```python {linenos=inline}
#!/usr/bin/env python3
"""php-restart-proof.py: which running PHP processes still run code that was replaced on disk?

Linux only; run with sudo. Exit code: 0 = all current, 1 = some stale, 3 = nothing matched.
It reads /proc/PID/exe and /proc/PID/maps, where a replaced file is marked "(deleted)".
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

DEFAULT = r"^(php|php-fpm[0-9.]*|php-cgi|php-fpm|frankenphp|apache2|httpd)$"


def stale_reasons(pid: int) -> list[str]:
    why = []
    try:
        exe = os.readlink(f"/proc/{pid}/exe")
        if exe.endswith(" (deleted)"):
            why.append(f"program replaced: {exe}")
        for line in Path(f"/proc/{pid}/maps").read_text(errors="replace").splitlines():
            path = line.split(None, 5)[-1] if len(line.split(None, 5)) == 6 else ""
            if re.search(r"\.so[0-9.]* \(deleted\)$", path) and "php" in path.lower():
                why.append(f"library replaced: {path}")
    except PermissionError:
        why.append("cannot read (run with sudo)")
    except FileNotFoundError:
        return []                              # process ended while we looked
    return sorted(set(why))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--match", default=DEFAULT)
    pattern = re.compile(ap.parse_args().match)

    rows, bad = 0, 0
    for entry in sorted(Path("/proc").iterdir(), key=lambda p: int(p.name) if p.name.isdigit() else 0):
        if not entry.name.isdigit():
            continue
        pid = int(entry.name)
        try:
            name = (entry / "comm").read_text().strip()
        except OSError:
            continue
        if not pattern.search(name):
            continue
        rows += 1
        why = stale_reasons(pid)
        status = "STALE" if why else "OK"
        bad += bool(why)
        print(f"{status:<6} pid {pid:<7} {name:<16} " + ("; ".join(why) if why else ""))

    if rows == 0:
        print("no matching process found: wrong --match, or PHP runs in a container")
        return 3
    print(f"\n{bad} of {rows} process(es) still run replaced code." if bad else f"\nAll {rows} process(es) run current code.")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
```

To test it without touching a real server, I used a stand-in. I copied `/bin/sleep` to a file named `php-fpm8.4`, started it, and then did what a package manager does: renamed a new file over it. That is not a real PHP-FPM, but the kernel behavior is the same. Here is the output of the four situations, with the long folder path shortened to `...` and each exit code moved to the end of its case:

```text
--- 1. process running, file untouched
OK     pid 70077   php-fpm8.4
All 1 process(es) run current code.                              exit=0

--- 2. file swapped on disk, process NOT restarted
STALE  pid 70077   php-fpm8.4   program replaced: .../fakebin/php-fpm8.4 (deleted)
1 of 1 process(es) still run replaced code.                      exit=1

--- 3. process restarted
OK     pid 70080   php-fpm8.4
All 1 process(es) run current code.                              exit=0

--- 4. nothing running
no matching process found: wrong --match, or PHP runs in a container
                                                                 exit=3
```

Look at the difference between cases 2 and 3. The file on disk was identical in both. Only the restart changed the answer.

I also tested the library path. I started a Python process that loaded a copy of a library named `libphp-stand-in.so`, replaced that file the same way, and ran the script with `--match '^python'`. It printed `STALE ... library replaced: .../libphp-stand-in.so (deleted)`. I did not test it against a real Apache with `mod_php`.

Three limits, so you do not trust a green line more than it deserves:

- **Containers.** A container's PHP lives in an image, and an image is never edited in place. A green line from this script tells you nothing about a container. For containers, rebuild with fresh base layers, recreate the container, and then ask the **running** container: `docker exec <name> php -v`.
- **Other users' processes.** Run it with `sudo`. Without it, the script prints `cannot read (run with sudo)` and marks the process STALE, on purpose: "I could not check" must not look like a pass. I saw exactly that line when I ran it as a normal user against root-owned processes.
- **Long-running app servers.** FrankenPHP, Laravel Octane and RoadRunner keep their workers alive for days. Add their process names with `--match`, and restart them by hand.

On Debian and Ubuntu, `needrestart` is a good second opinion: it lists services that still use outdated libraries after an upgrade.

![Three rows with test results. Running and untouched shows OK. File replaced on disk without a restart shows STALE. Restarted shows OK. A note says the stand-in program was a copy of sleep, not a real PHP-FPM.](/img/php-security-release-tonight-restart-proof-2.png)

## The other clock: PHP 8.2 ends in 14 days

There is a second date on php.net's supported-versions page, and today's release makes it closer. I read it live this morning:

| Branch | Active support until | Security support until |
|---|---|---|
| 8.2 | ended (Dec 2024) | **31 Dec 2026** |
| 8.3 | ended (Dec 2025) | 31 Dec 2027 |
| 8.4 | **31 Dec 2026** | 31 Dec 2028 |
| 8.5 | 31 Dec 2027 | 31 Dec 2029 |
| 8.6 | 31 Dec 2028 | 31 Dec 2030 |

From today, 14 days remain until Dec 31. Here is my own arithmetic, and I label it as mine: php.net calls these "part of PHP's regular four-week release cycle". Nov 19 to Dec 17 is 28 days. Four weeks after today is **Jan 14, 2027**, which is after 8.2's last security day. If the cycle holds, tonight's release is the last regular one that covers 8.2. php.net does not say that, and a project can ship an extra release when it needs to, so treat it as a planning assumption and not as a promise.

![A date line from Dec 17 to Jan 14. Marks show today, Dec 31 as the end of security support for PHP 8.2, and Jan 14 as the next regular release date by four-week arithmetic, labelled as the author's calculation.](/img/php-security-release-tonight-restart-proof-3.png)

What this means for you is a decision with a name next to it:

- **If nothing you run is on 8.2**, check that "nothing" is true in the inventory; an old queue-worker container is easy to miss.
- **If something is on 8.2**, the patch tonight is not the finish line. Put a date and an owner on the move to a supported line. PHP 8.3 has security support until Dec 31, 2027, and that is the smaller jump.
- **If you are on 8.4**, nothing breaks on Dec 31. Regular bug-fix support ends that day, and security fixes continue until Dec 31, 2028.

{{< field-note title="Field note" >}}
On the Laravel and Vue SaaS projects I maintain, the Modoo family, the person who patches is often not the person who built the server. That is why my inventory file has a column called "restart command" and a column called "how to prove it". A new colleague should be able to read one line, run one command, and see one word, OK or STALE, without asking me. I trust that test more than any checklist item that says "patch applied".
{{< /field-note >}}

## What you should do Monday morning

Items 1 to 4 are for today. The rest can wait until Monday.

1. Run `php-release-watch.py` once now, so the baseline holds the versions listed today: 8.2.36, 8.3.37, 8.4.28, 8.5.13, 8.6.0. Start the `until` loop in a terminal you will see tonight.
2. Write the restart command and the rollback target next to each place PHP runs.
3. Tell one person they own the patch, and hold other deploys between about 20:30 and 22:30 Jakarta time.
4. At the window, read php.net first, then the advisories for your branch, then patch, restart, and run `sudo python3 php-restart-proof.py`.
5. On Monday, save both scripts in the repository next to the deploy notes, and link the inventory file.
6. If any line in the inventory says PHP 8.2, put Dec 31, 2026 on the calendar and name an owner for the move.

If you are new to this site, start at [/start-here/](/start-here/). The "where does it run, who owns it" question appears for [PHP 8.5.9 as a runtime patch contract](/blog/php-8-5-9-runtime-patch-inventory/), for [Node.js on patch day](/blog/node-patch-day-where-your-version-lives/) and for [PostgreSQL 14 reaching end of life](/blog/postgresql-14-end-of-life-one-query/). More Laravel and Vue maintenance notes live under [/laravel-vue-saas/](/laravel-vue-saas/), and the tools I keep are under [/developer-tools/](/developer-tools/).

## Further reading

{{< source href="https://www.php.net/archive/2026.php" label="php.net: News Archive 2026, including the Dec 16 notice of the critical security release" >}}

{{< source href="https://www.php.net/supported-versions.php" label="php.net: supported versions and end-of-life dates" >}}

{{< source href="https://www.php.net/releases/active.php" label="php.net: current version of each active branch (JSON, used by the watcher)" >}}

{{< source href="https://github.com/php/php-src/security/advisories" label="php-src: published security advisories on GitHub" >}}
