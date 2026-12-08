---
title: "An Unprivileged User on Your Server Can Take Over Your App's Port. Here Is the Check to Run Today"
date: 2026-12-08T07:00:00+07:00
draft: false
slug: "linux-tcp-port-takeover-check-your-kernel"
description: "A Linux kernel bug lets an unprivileged user take over a TCP port another program uses. What the sources say, a read-only checker, and what it found on my own server."
topics: ["tutorials"]
tags: ["linux", "kernel", "cve", "tcp", "security", "debian", "sysadmin", "ci"]
cover: /covers/linux-tcp-port-takeover-check-your-kernel.png
seo:
  primaryQuery: "CVE-2026-143532 linux tcp port hijack"
  secondaryQueries:
    - "how to check linux kernel patched cve-2026-143532"
    - "which ports listen on 0.0.0.0 linux /proc/net/tcp"
    - "linux kernel 6.12.121 6.6.164 6.1.194 tcp fix"
---

On Dec 7, 2026, a security researcher posted to the oss-security mailing list about a bug in the Linux kernel. The impact statement in that post: "An unprivileged user, process, or sandboxed app can hijack a port in use by another process and get all of its traffic."

The program that owns the port keeps running. It is never stopped, restarted or sent an error. Its new clients simply start talking to someone else.

If that sounds abstract, here is the plain version. A port is a numbered door on your server (3000, 3306, 8000) where a program waits for connections. The kernel's job is to make sure one door has one owner. For this bug, there is a way to get a second owner in without the kernel saying no.

<!--more-->

The experience-based judgment I keep coming back to is simple: the question is not whether your service is up, it is whether the kernel under it still enforces "one door, one owner."

Before writing this I did three things. I read the primary posts, not summaries of them. I wrote a small read-only checker and tested it against real sockets on a machine I control. And I ran it on my own server. I did **not** run the public exploit, and I will explain why below.

## What the sources actually say

Four pages carry the facts: the oss-security post from Dec 7 (20:11 UTC), the finder's own write-up, the kernel CVE team's announcement, and Debian's security tracker. I read all four this morning, Dec 8, around 08:00 WIB.

- **What it is:** a TCP bind shortcut in the kernel skips a conflict check when it should not. The CVE id is CVE-2026-143532.
- **Who can use it:** an unprivileged local user, process or sandboxed app. The CVSS vector in the post is `AV:L/AC:L/PR:L/UI:N`, scored 7.8 High by the kernel CVE team. "L" means local: the attacker needs to run code on the same machine. This is not something a scanner on the internet can do to you.
- **What it needs:** a service listening on TCP `0.0.0.0`, and not also on IPv6. Ports below 1024 are not reached by the public proof of concept, because it needs to bind a port first and low ports require privilege.
- **Which kernels:** every kernel from v4.11 (April 30, 2017) up to v7.4-rc3, whatever the configuration.
- **Where it is fixed:** v7.4-rc4 and the stable releases listed below.
- **Mitigation:** update the kernel. The write-up says there is no general mitigation without side effects.

| Series | First release with the fix |
| --- | --- |
| 6.1 | 6.1.194 |
| 6.6 | 6.6.164 |
| 6.12 | 6.12.121 |
| 6.18 | 6.18.67 |
| 7.3 | 7.3.8 |
| 7.4 | 7.4-rc4 |

The timeline: the researcher found the bug on Nov 6. A fix was posted publicly on Nov 11 and applied to the networking tree on Nov 16. It shipped in v7.4-rc4 on Nov 22 and in the stable releases on Dec 6. The CVE id came on Dec 7.

What the pages do **not** say is as useful as what they do. They do not say when each distribution ships a fixed kernel. They do not say what a container on a shared host can do. They do not report anyone exploiting it in the wild. I will not guess at any of those.

## The bug in plain words

You do not need kernel knowledge for this part. Here is the story the write-up tells.

When a program asks for a port, the kernel normally checks it against every program already using that port and refuses it if they would clash. That check gets slow when a service opens thousands of listeners on one port, so the kernel added a shortcut years ago: it remembers one listener that already passed the check, and lets later, similar listeners skip the check.

The bug is in "similar." The shortcut compared addresses, but it ignored two socket options that also decide whether two listeners clash: which network interface a listener is bound to, and whether it is IPv6-only. So a listener that is IPv6-only could end up being treated as "similar" to a dual-stack one that does clash.

![A three-step flow: the victim listens on 0.0.0.0 port P; the attacker binds an IPv6-only socket, which the kernel checks and remembers; the attacker then binds a dual-stack socket, which the kernel admits without a check.](/img/linux-tcp-port-takeover-check-your-kernel-1.png)

The attack, in the order the write-up gives it:

1. The victim's service is listening on `0.0.0.0:P`.
2. The attacker binds an IPv6-only socket on `[::]:P`. It shares no address with the victim, so the kernel checks it, accepts it and remembers it.
3. The attacker binds a dual-stack socket on `[::]:P`. That one does clash with the victim, but it looks like the remembered one, so the kernel admits it without checking.
4. To win the victim's connections, the attacker adds one such socket per network interface and per CPU. A listener bound to the interface and CPU that handle a connection is a better match than the victim's listener, so it receives the new connections.

That last step is why the victim notices nothing. It still holds its socket. It is just no longer the best match for anyone who connects.

The fix, according to the write-up, keeps the optimization. It takes the shortcut only when the new socket also matches the remembered one in family, IPv6-only mode, bound interface and `SO_REUSEADDR`. By the researcher's measurement, binding 16,384 identical listeners took 9.80 ms before the fix and 9.86 ms after.

## Who has to care, and who does not

Because the attacker has to run code on your machine, the risk is the other things that run code there. The sources do not list scenarios, so what follows is my reading, not a quote.

- **A shared server** where several people or customers have accounts. This is the textbook case.
- **A CI runner or build server** that runs code from pull requests, install scripts and test suites on the same machine as a service you care about.
- **A development VM** where you run tools you did not write.
- **A machine where a coding agent runs commands.** If an agent or a dependency's install script runs as a different user than your database or web service, that user is the "other user" in this bug. I am not saying agents do this. I am saying the question changed from "someone breaks in" to "something I invited runs here."

You can mostly relax if you run one trusted service, as the only user, on a dedicated VM, with nothing else executing code. That is still a reason to patch in the normal window, not in the middle of the night.

The shape also helps you triage. The attack needs a listener on `0.0.0.0` at port 1024 or above, with no matching listener on `[::]`. A service on `127.0.0.1` is a different shape, and the sources do not discuss it, so I do not claim it is safe or unsafe. A service that listens on both `0.0.0.0` and `[::]` makes the first attacker step fail, according to the proof of concept's own error message.

## The check: which of your ports are in that shape

You can see this on your own machine without any exploit. Linux publishes every listening TCP socket in two read-only files: `/proc/net/tcp` for IPv4 and `/proc/net/tcp6` for IPv6. A listener on `0.0.0.0` has the address `00000000`. A listener on `[::]` has 32 zeros. The checker below reads both files and prints ports that are on `0.0.0.0`, at 1024 or above, with no `[::]` listener on the same port.

It also looks at your kernel string, but only trusts it in one case. A plain upstream version such as `6.12.121` can be compared against the table above. A distro string such as `6.8.0-147-generic` or `6.1.0-28-amd64` does not carry the upstream patch level in a way you can compare, so the script says so instead of guessing.

```python {linenos=inline}
#!/usr/bin/env python3
"""Two questions for CVE-2026-143532 (Linux TCP port takeover). Standard library only.

1. Which TCP ports does this machine listen on at 0.0.0.0, port >= 1024,
   with no matching listener on [::]?  That is the shape the public write-ups
   say can be taken over.
2. Does the kernel string settle the patch question?  Only for plain upstream
   version numbers.  Distro strings (6.8.0-147-generic, 6.1.0-28-amd64) do not.

Read-only: it parses /proc/net/tcp and /proc/net/tcp6 and platform.release().
"""
import platform
import re
import sys

# Upstream stable releases that contain the fix (oss-security + kernel CNA, Dec 7 2026).
FIXED = {(6, 1): 194, (6, 6): 164, (6, 12): 121, (6, 18): 67, (7, 3): 8}
ANY_V4 = "00000000"
ANY_V6 = "0" * 32


def listeners(path):
    """Return {port: {local_address_hex, ...}} for sockets in LISTEN state (0A)."""
    found = {}
    try:
        with open(path) as fh:
            rows = fh.read().splitlines()[1:]
    except FileNotFoundError:
        return found
    for row in rows:
        cols = row.split()
        addr, port_hex = cols[1].split(":")
        if cols[3] == "0A":
            found.setdefault(int(port_hex, 16), set()).add(addr)
    return found


def risky_ports(v4, v6):
    """Ports on 0.0.0.0 (>=1024) that have no [::] listener next to them."""
    return sorted(
        port
        for port, addrs in v4.items()
        if ANY_V4 in addrs and port >= 1024 and ANY_V6 not in v6.get(port, set())
    )


def kernel_verdict(release):
    """Compare only plain upstream versions. Everything else is 'ask your distro'."""
    m = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)(-rc(\d+))?", release)
    if not m:
        return "distro-string", "distro kernel string: this number cannot answer it, read your distro's advisory"
    major, minor, patch = int(m[1]), int(m[2]), int(m[3])
    rc = int(m[5]) if m[5] else None
    if (major, minor) == (7, 4):
        return ("affected", "7.4 release candidate before rc4") if rc is not None and rc < 4 else ("fixed", "7.4-rc4 or later")
    if (major, minor) in FIXED:
        need = FIXED[(major, minor)]
        return ("fixed", f"{major}.{minor}.{patch} >= {major}.{minor}.{need}") if patch >= need else (
            "affected", f"{major}.{minor}.{patch} < {major}.{minor}.{need}")
    return "no-upstream-fix", f"no upstream fix is listed for the {major}.{minor} series"


def main():
    v4 = listeners("/proc/net/tcp")
    v6 = listeners("/proc/net/tcp6")
    ports = risky_ports(v4, v6)
    release = sys.argv[1] if len(sys.argv) > 1 else platform.release()
    verdict, why = kernel_verdict(release)
    print(f"listeners in the vulnerable shape (0.0.0.0, port >= 1024, no [::]): {len(ports)}")
    for p in ports:
        print(f"  port {p}")
    print(f"kernel: {release}")
    print(f"verdict: {verdict} ({why})")


if __name__ == "__main__":
    main()
```

To see the verdict format, pass a kernel string as the first argument. These two lines are real output:

```bash
python3 listener_check.py 6.12.121 | tail -2
# kernel: 6.12.121
# verdict: fixed (6.12.121 >= 6.12.121)

python3 listener_check.py 6.1.0-28-amd64 | tail -2
# kernel: 6.1.0-28-amd64
# verdict: distro-string (distro kernel string: this number cannot answer it, read your distro's advisory)
```

Two limits you should know. It reads the network namespace of the process that runs it, so run it where the service runs, and inside a container it only sees that container's sockets. And it tells you which ports are in the shape, not which program owns them. For the owner, `ss -ltnp` is the usual tool. I did not run it for this post because `ss` is not installed in my own container.

![A four-row diagram: a listener on 0.0.0.0 alone is flagged; a dual-stack [::] listener, a loopback-only listener, and a 0.0.0.0 listener with a matching [::] listener are not flagged.](/img/linux-tcp-port-takeover-check-your-kernel-2.png)

## How I tested the checker

A checker that has never seen a positive case proves nothing. So the first test used real sockets on the machine, in a throwaway script. It opens four listeners on random free ports:

- a plain `0.0.0.0` listener (should be flagged),
- a dual-stack `[::]` listener (should not),
- a `127.0.0.1` listener (should not),
- a `0.0.0.0` listener with a matching IPv6-only `[::]` listener on the same port (should not).

It then asserts that exactly the first one is in the checker's output. It also runs the kernel-string logic against 17 strings: the five stable fix numbers and the number just below each, 7.4 release candidates, series with no upstream fix, and three distro strings. The result:

```text
flagged ports: [41637]
socket cases: 4/4 as expected (0.0.0.0 only flagged; dual-stack, loopback, 0.0.0.0+[::] not flagged)
kernel verdict cases: 17/17 as expected
```

Passing the test shows the script reads the files the way I described. It does not show that a given server is safe or vulnerable. That needs the next step.

## What it found on my own server

I ran it on the machine that runs my own automations. It reported **two** listeners in the vulnerable shape. I am not listing the ports, because that is a free map of my services for no benefit to you.

The kernel string is a `-generic` build in the 6.8 series. The operating system files in the same environment say Debian 13. That mismatch is itself the lesson. A `-generic` kernel name is Ubuntu-style, while the userland is Debian, which tells me the kernel does not come from the image I can upgrade from inside. It comes from the host underneath. My reading is that this is a container or similar setup. Running `apt upgrade` inside it would change nothing about the kernel.

So here is what I can and cannot say. I can say two listeners match the shape. I cannot say whether the host kernel has the fix. A 6.8 series number does not appear in the upstream table, but distro kernels carry their own backports, so that proves nothing in either direction. When I read Ubuntu's page for this CVE this morning, it returned 404. I did not run the public exploit to find out, because a deterministic exploit that takes over a port is not something to start on a shared host to satisfy my curiosity. That answer belongs to whoever owns the host kernel.

## Why a version number alone cannot answer it

This is the part I would have gotten wrong if I had trusted my own arithmetic. Debian's security tracker for this CVE, read this morning:

| Debian release | Package version | Status |
| --- | --- | --- |
| bookworm | 6.1.176-1 | vulnerable |
| bookworm (security) | 6.1.194-1 | vulnerable |
| trixie | 6.12.117-1 | vulnerable |
| trixie (security) | 6.12.121-1 | fixed |
| forky | 7.3.6-1 | vulnerable |
| sid | 7.3.8-1 | fixed |

The bookworm security row is the one that surprised me. Upstream 6.1.194 is named as fixed, yet the tracker lists Debian's `6.1.194-1` as vulnerable. I do not know why. It can be tracker lag, since the tracker links a security advisory (DSA-6688-1) only on the trixie line, or it can be a different build. I did not investigate further, and I am not claiming either explanation.

![A comparison of Debian tracker rows: trixie security 6.12.121-1 is fixed, bookworm security 6.1.194-1 is listed vulnerable, forky 7.3.6-1 is vulnerable, sid 7.3.8-1 is fixed.](/img/linux-tcp-port-takeover-check-your-kernel-3.png)

The practical rule: for a kernel you got from a distribution, the answer comes from the distribution's tracker or advisory for the CVE id, not from comparing your version to the upstream table. Use the upstream table for kernels you built yourself or took straight from kernel.org.

Two more habits belong with that rule. A kernel fix does nothing until you boot into it: the proof is `uname -r` showing the new kernel after a reboot, not the package manager saying "installed." And on a host you rent, find out who updates the kernel. On a VPS it is usually you. On a container platform it is the platform.

## What the sources say to do

The oss-security post and the write-up agree: update the kernel. They also describe a workaround, with a caveat. Restricting unprivileged port binding, or limiting which ports each service may bind, can prevent the attack. Both pages warn that this is specific to each system and can break existing services, and the post says there is no general mitigation without side effects.

I would not invent a firewall rule for this. A firewall in front of the machine does not help, because the attacker is already on it. If you cannot patch this week, the interim step the shape of the bug points to is about exposure: reduce who can run code on the box. Narrowing a service's bind address is good hygiene anyway, but the sources do not say it stops this bug, and they say nothing about loopback-only listeners, so do not count it as a fix.

{{< field-note title="Field note" >}}
On a small team, the real question behind a local bug is "who can run code on this machine?" and the honest answer is usually longer than the staff list. A Laravel and Vue SaaS server has the web process, the queue workers, a deploy user, the database, a build step that runs package install scripts, and often a CI runner someone added "temporarily." Each of those is a user. When I take over a service, before reading the application code I write down three things: which users exist, which of them run code I did not write, and which ports sit on `0.0.0.0`. This post is a design argument plus a measurement of my own server, not an incident I lived through. If you run several small services, as in the [AI agent operations notes](/ai-agent-operations/), keep that list next to the host list, so "who can touch port 3000" is a lookup and not a meeting.
{{< /field-note >}}

## What this post is not saying

- It is not saying you are being attacked. Neither page reports exploitation in the wild.
- It is not saying a coding agent or a CI job is dangerous by default.
- It is not saying my server is vulnerable. I know the shape matches. I do not know whether the host kernel has the fix.
- It is not a test of the exploit. I never ran it.

## What you should do Monday morning

1. **List who can run code on each server.** Include deploy users, CI runners, build tools and anything an agent or script executes. Write the list down.
2. **Run the checker on each machine, where the service runs.** Save the output with the date. For each port it prints, write the program that owns it (use `ss -ltnp` or your usual tool).
3. **Find out where your kernel comes from.** Run `uname -r`. If it is a plain upstream number, compare it to the table. If it is a distro string, open your distro's tracker page for CVE-2026-143532 and read the line for your release.
4. **If the tracker says fixed for your release, install the update and reboot,** then run `uname -r` again and keep the new line. If it says vulnerable or has no entry yet, write down the date you checked and re-check in a few days.
5. **On rented hosts and containers, ask who updates the kernel.** On a VPS that is you. In a container it is the platform or the host owner. Send them the CVE id and your listener list.
6. **Narrow what you can, as hygiene and not as a fix.** For each flagged port, ask the owner of the service whether it needs to listen on every address. If not, plan a bind-address change and test it before rollout. The patch is still the answer.

If you want a deployment-free habit that pairs well with this list, [a Laravel .env and log file check](/blog/laravel-env-log-credential-targets-three-requests/) is the same discipline from the outside: look at what your machine exposes before an attacker does. Earlier notes on [where your Node version lives after a patch day](/blog/node-patch-day-where-your-version-lives/) and [a Chrome rule that depends on the chain above your certificate](/blog/chrome-p256-ca-keys-march-15-check-your-chain/) are two more cases where "is it patched" depends on a layer you do not control. The [developer tools notes](/developer-tools/) and [start here](/start-here/) collect the rest of the checklists.

## Further reading

{{< source href="https://www.openwall.com/lists/oss-security/2026/12/07/3" label="oss-security: CVE-2026-143532, Linux TCP port hijack by unprivileged users (Dec 7, 2026)" >}}

{{< source href="https://agus.red/writeups/tcp-port-hijack/" label="Finder's write-up: TCP port hijack through a bind shortcut" >}}

{{< source href="https://lore.kernel.org/linux-cve-announce/2026120708-CVE-2026-143532-876d@gregkh/" label="Kernel CVE team announcement, with affected and fixed versions" >}}

{{< source href="https://security-tracker.debian.org/tracker/CVE-2026-143532" label="Debian security tracker: CVE-2026-143532" >}}
