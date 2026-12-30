---
title: "AI Agent Zombie Detection: Catch Frozen Backends"
date: 2026-06-24T07:00:00+07:00
lastmod: 2026-12-30T09:15:00+07:00
draft: false
slug: "your-ai-agent-pipeline-has-no-zombie-detection-heres-how-to-add-it"
description: "How to detect frozen AI backends without polling using read timeouts, OS selectors, process-group wall-clock limits, progress checkpoints, and output checks."
answer: "Detect a frozen AI backend without polling by combining socket read timeouts (`requests` `timeout=(connect, read)` or `httpx` `read`), OS-level I/O waiting (`selectors.DefaultSelector`), and a hard process-group wall-clock limit (`start_new_session=True` with `os.killpg`). Add atomic progress checkpoints and output freshness checks, because idle timeouts alone miss keepalive loops and exit-0 stale files."
topics: ["ai", "ai-agents"]
tags: ["ai-agents", "zombie-detection", "timeouts", "monitoring", "python", "systemd"]
cover: /covers/ai-agent-zombie-detection.png
seo:
  primaryQuery: "AI agent zombie detection"
  secondaryQueries:
    - "detect frozen ai backend without polling"
    - "zombie AI agent pipeline"
    - "agent pipeline monitoring"
---

A zombie AI agent task is a job whose process is still alive — or even exited with status `0` — while the work stopped moving. Traditional uptime checks watch whether a PID exists or a container is healthy. They do not tell you whether a tool call hung, a streaming LLM response froze mid-sentence, or a scheduled worker finished without updating its output file.

*Updated on December 30, 2026: replaced the earlier `ThreadPoolExecutor` timeout snippet (which blocks on exit in Python) with process-group and event-driven detection tested on Python 3.12.3, added the no-polling section with explicit limitations, and removed unverified third-party statistics.*

<!--more-->

## How do you detect a frozen AI backend without polling?

You do not need a background loop that wakes up every few seconds to ask "is it stuck yet?". Three standard mechanisms let the operating system or HTTP client wake your code only when data arrives or a silence budget expires.

### 1. Streaming HTTP read timeouts (`requests` and `httpx`)

When your agent calls an LLM API over a streaming response (such as Server-Sent Events), a **read timeout** bounds how long the socket waits for the next bytes from the server. As long as tokens keep arriving, the stream can run for minutes; when the backend freezes, the OS socket timer fires without any polling loop.

Two Python HTTP libraries behave very differently by default (checked against official docs on December 30, 2026):

| Library | Default timeout | What `read` bounds |
|---|---|---|
| `requests` | None — hangs until you pass `timeout=` | Seconds the client waits between bytes sent from the server |
| `httpx` | 5 seconds of network inactivity | Maximum duration to wait for a chunk of data (`connect`, `read`, `write`, `pool` are configured separately) |

[Source: https://requests.readthedocs.io/en/latest/user/advanced/] [Source: https://www.python-httpx.org/advanced/timeouts/]

One catch we hit while testing `requests` on Python 3.12.3 against a local hanging SSE endpoint: when a stream stalls **after** headers arrive, `resp.iter_lines()` does not raise `requests.exceptions.ReadTimeout`. `urllib3` raises `ReadTimeoutError`, and `requests` wraps it as `requests.exceptions.ConnectionError`. If your `except` block only catches `ReadTimeout`, a mid-stream freeze escapes your handler:

```python
import requests

try:
    with requests.get(url, stream=True, timeout=(3.05, 30.0)) as resp:
        resp.raise_for_status()
        for line in resp.iter_lines(chunk_size=1, decode_unicode=True):
            if line:
                handle_event(line)
except (requests.exceptions.ReadTimeout, requests.exceptions.ConnectionError) as exc:
    # Mid-stream read timeouts surface as ConnectionError wrapping urllib3 ReadTimeoutError
    handle_frozen_backend(exc)
```

In our local test with `timeout=(2.0, 0.6)`, the stream received `data: token-1` and `data: token-2`, froze, and raised `requests.exceptions.ConnectionError` (wrapping `urllib3.exceptions.ReadTimeoutError`) at `0.81s`.

### 2. Kernel I/O waiting on subprocess pipes (`selectors`)

If your pipeline wraps a CLI coding agent or local worker process, Python's `selectors` module provides high-level I/O multiplexing over the OS kernel (`epoll` on Linux, `kqueue` on macOS). `DefaultSelector.select(timeout=...)` sleeps in the kernel until the pipe becomes readable or the idle window expires — zero busy-waiting. [Source: https://docs.python.org/3/library/selectors.html]

Platform note from the Python documentation: on Unix, `selectors` supports both sockets and pipes; on Windows, it supports sockets but not pipes. [Source: https://docs.python.org/3/library/selectors.html]

### 3. Push-based service watchdogs (`systemd`)

For long-running Linux agent daemons, `systemd` supports push-based liveness without an external poller. Setting `WatchdogSec=` in the unit file requires the service to call `sd_notify(3)` with `"WATCHDOG=1"` at least once per window; if it misses the deadline, `systemd` puts the unit in a failed state and terminates it with `SIGABRT` (or `WatchdogSignal=`). Pair it with `Restart=on-watchdog` or `on-failure` for automatic recovery. [Source: https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html]

Two important `systemd` details:
- Call `"WATCHDOG=1"` only after real work advances (a tool call finishes, a job step commits), never from an independent background timer thread that keeps pinging while the worker is deadlocked.
- `RuntimeMaxSec=` enforces a hard wall-clock runtime cap on active services, **but has no effect on `Type=oneshot` services** (use `TimeoutStartSec=` to bound oneshot jobs). [Source: https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html]

### What "without polling" still misses

Event-driven timeouts solve idle hangs cleanly, but they have three real limits you must plan around:

1. **Keepalive pings and token loops reset the idle timer.** If a backend sends periodic SSE comments (`: ping`) or an agent loops printing retries, bytes keep arriving and the read timeout never fires. You still need a hard wall-clock timeout.
2. **Slow reasoning models look identical to frozen backends until the first byte.** A 5-second `httpx` default read timeout will cut off healthy thinking models or slow tool steps. Size your read timeout above your worst-case gap between events.
3. **Half-open network drops wait for the timer.** When a remote host disappears without sending a TCP FIN or RST, the kernel does not signal EOF immediately; your socket read timeout is what breaks the wait.

## Why `ThreadPoolExecutor` timeouts leave zombies running

A common Python pattern wraps an agent call in `with ThreadPoolExecutor(max_workers=1)` and calls `future.result(timeout=...)`, followed by `future.cancel()`. That pattern does not stop a zombie task, for two documented reasons:

- `Future.cancel()` returns `False` if the call is already executing; Python cannot forcibly kill a running thread. [Source: https://docs.python.org/3/library/concurrent.futures.html]
- Using `ThreadPoolExecutor` as a `with` context manager calls `shutdown(wait=True)` on exit, which blocks until the hung thread finishes anyway. [Source: https://docs.python.org/3/library/concurrent.futures.html]

We verified this on Python 3.12.3 with a function that sleeps for `3.0s` under `future.result(timeout=0.5)`: `TimeoutError` fired at `0.5s`, `future.cancel()` returned `False`, and exiting the `with` block still blocked until `3.0s`.

## Hard wall-clock limits and process-group cleanup

To actually terminate a frozen agent — including any shell commands or tool subprocesses it spawned — run the agent in its own OS process session and enforce both an **idle timeout** (no output for `N` seconds) and a **wall-clock timeout** (maximum total duration).

In Python's `subprocess` module, `subprocess.run(..., timeout=...)` kills the direct child when the timeout expires. [Source: https://docs.python.org/3/library/subprocess.html] Passing `start_new_session=True` calls `setsid()` in the child on POSIX systems, placing the agent and every grandchild process it spawns into one process group that you can terminate together with `os.killpg`. [Source: https://docs.python.org/3/library/subprocess.html]

```python
import json
import os
import selectors
import signal
import subprocess
import time
from pathlib import Path


def kill_process_group(proc: subprocess.Popen) -> None:
    try:
        os.killpg(proc.pid, signal.SIGTERM)
        proc.wait(timeout=0.5)
    except (ProcessLookupError, subprocess.TimeoutExpired):
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.wait()


def run_agent_with_watchdog(
    cmd: list[str],
    idle_timeout: float,
    wall_clock_timeout: float,
    checkpoint_path: Path,
) -> tuple[str, list[str], float]:
    started = time.monotonic()
    deadline = started + wall_clock_timeout
    lines: list[str] = []

    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,
    )
    assert proc.stdout is not None
    os.set_blocking(proc.stdout.fileno(), False)

    sel = selectors.DefaultSelector()
    sel.register(proc.stdout, selectors.EVENT_READ)
    buf = b""

    try:
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                kill_process_group(proc)
                return "ZOMBIE_WALL_CLOCK_TIMEOUT", lines, time.monotonic() - started

            events = sel.select(timeout=min(idle_timeout, remaining))
            if not events:
                reason = (
                    "ZOMBIE_WALL_CLOCK_TIMEOUT"
                    if time.monotonic() >= deadline
                    else "ZOMBIE_IDLE_TIMEOUT"
                )
                kill_process_group(proc)
                return reason, lines, time.monotonic() - started

            chunk = proc.stdout.read(4096)
            if not chunk:
                break
            buf += chunk
            while b"\n" in buf:
                raw_line, buf = buf.split(b"\n", 1)
                text = raw_line.decode("utf-8", errors="replace").strip()
                if text:
                    lines.append(text)
                    tmp = checkpoint_path.with_suffix(".tmp")
                    tmp.write_text(
                        json.dumps(
                            {"updated_at": time.time(), "events": len(lines), "last": text}
                        ),
                        encoding="utf-8",
                    )
                    os.replace(tmp, checkpoint_path)
    finally:
        sel.close()
        proc.stdout.close()
        if proc.stderr:
            proc.stderr.close()

    try:
        rc = proc.wait(timeout=max(0.1, deadline - time.monotonic()))
    except subprocess.TimeoutExpired:
        kill_process_group(proc)
        return "ZOMBIE_WALL_CLOCK_TIMEOUT", lines, time.monotonic() - started
    return ("COMPLETED" if rc == 0 else f"FAILED_EXIT_{rc}"), lines, time.monotonic() - started
```

Note one limitation: this helper reads `stdout` directly and leaves `stderr` unread until exit. If your agent writes large logs to `stderr`, merge them with `stderr=subprocess.STDOUT` or register `stderr` on the same `DefaultSelector` so the OS pipe buffer never fills and blocks the child.

## Progress checkpoints and output verification

Timeouts catch hangs. They do not catch a task that exits `0` without writing a fresh, valid artifact.

Write progress checkpoints atomically (`write_text` to a `.tmp` sibling, then `os.replace`) only when real work completes — an event received, a step saved, a record processed. Then verify the final output file **against the start time of this run** before marking the job successful:

```python
import json
from pathlib import Path


def verify_output(
    output_path: Path,
    run_started_epoch: float,
    min_bytes: int,
    required_fields: list[str],
) -> tuple[bool, list[str]]:
    errors: list[str] = []
    if not output_path.exists():
        return False, [f"missing: {output_path.name}"]

    stat = output_path.stat()
    if stat.st_size < min_bytes:
        errors.append(f"too small: {stat.st_size} bytes (min {min_bytes})")
    if stat.st_mtime < run_started_epoch:
        errors.append("stale: file was written before this run started")

    try:
        data = json.loads(output_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return False, errors + [f"invalid JSON: {exc.msg}"]

    for field in required_fields:
        val = data.get(field)
        if val is None or val == "":
            errors.append(f"missing or empty field: {field}")

    return len(errors) == 0, errors
```

Comparing `stat.st_mtime < run_started_epoch` catches a classic silent failure: yesterday's valid JSON file is still sitting on disk, today's agent exited `0` without touching it, and a naive "file exists and parses" check calls the run green.

## What we tested — and what we did not

We ran all six scenarios above on Linux with Python 3.12.3 using local subprocesses and a local `http.server` SSE endpoint on December 30, 2026:

![Six zombie cases tested on Python 3.12.3 showing ThreadPoolExecutor blocking, selectors idle timeout, wall-clock cap, HTTP read timeout, stale output rejection, and healthy pass](/img/zombie-detection-tests.png)

- **Tested locally:** the `ThreadPoolExecutor` exit block (`3.0s` instead of `0.5s`), `selectors` idle kill including grandchild cleanup (`0.66s`, grandchild dead), wall-clock kill during a keepalive ping loop (`1.0s` after 7 pings), `requests` mid-stream read timeout (`0.81s`, `ConnectionError` wrapping `urllib3.exceptions.ReadTimeoutError`), exit-`0` stale-file rejection, and a healthy run (`0.38s`).
- **Not tested in this run:** live third-party LLM provider streams, Windows pipes (where `selectors` does not support pipes), and a live `systemd` unit with `sd_notify`.

{{< field-note title="Field note" >}}
A zombie agent is dangerous because it looks busy enough to avoid attention. Do not trust a green PID or an exit code of `0`. Pair an event-driven idle timeout with a hard process-group wall-clock cap, and require a fresh, validated artifact before calling the run complete.
{{< /field-note >}}

## What you should do Monday morning

1. Search your agent code for `requests.` calls missing `timeout=` and `ThreadPoolExecutor` timeout wrappers, and move hung-prone runs into isolated subprocesses with `start_new_session=True`.
2. Set both a **read/idle timeout** (sized above your slowest normal gap between tokens or tool events) and a **hard wall-clock cap** (to catch keepalive loops).
3. If you stream with Python `requests`, catch `requests.exceptions.ConnectionError` alongside `ReadTimeout` so mid-stream stalls do not bypass recovery.
4. Record `run_started_epoch = time.time()` before each job and fail the run if the expected output file is missing, invalid, or older than `run_started_epoch`.

## Further reading

- [Python docs: `concurrent.futures`](https://docs.python.org/3/library/concurrent.futures.html)
- [Python docs: `selectors`](https://docs.python.org/3/library/selectors.html)
- [Python docs: `subprocess`](https://docs.python.org/3/library/subprocess.html)
- [HTTPX docs: Timeouts](https://www.python-httpx.org/advanced/timeouts/)
- [Requests docs: Timeouts](https://requests.readthedocs.io/en/latest/user/advanced/#timeouts)
- [systemd.service manual (`WatchdogSec=`, `RuntimeMaxSec=`)](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html)
- [Long-Running AI Agents: How to Run One for Hours Safely](/blog/long-running-ai-agents-from-demos-to-production/)
- [claude -p Exit Code 0 but Nothing Happened: How to Catch It](/blog/claude-p-exit-0-skipped-step/)
- [A Green Cron Exit Is Not a Finished Job](/blog/a-green-cron-exit-is-not-a-finished-job/)
- [AI Agent Operations hub](/ai-agent-operations/)
