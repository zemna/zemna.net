---
title: "A Claude API Call Can Succeed and Hand Back Nothing to Parse. I Fed Five Responses to the SDK"
date: 2026-12-27T07:00:00+07:00
draft: false
slug: "claude-schema-enforcement-failed-200-response-no-data"
description: "Anthropic says structured outputs no longer guarantee a schema match on its newest models. I replayed five response shapes through the Python SDK on a local mock, found the one that fails silently, and built a guard that handles all five."
topics: ["ai-agents"]
tags: ["claude-api", "structured-outputs", "anthropic-sdk", "python", "pydantic", "error-handling", "json-schema"]
cover: /covers/claude-schema-enforcement-failed-200-response-no-data.png
seo:
  primaryQuery: "claude schema_enforcement_failed stop reason"
  secondaryQueries:
    - "claude structured outputs no longer guarantee schema match"
    - "anthropic messages.parse parsed_output none"
    - "claude api 200 response empty content stop_reason"
    - "handle claude refusal and max_tokens with json schema"
---

You ask Claude to pull a name and a company out of an email. The call returns HTTP 200. The SDK does not throw. Your code gets `None` back, the `if contact:` line skips it, and nothing is logged. A week later somebody asks why one contact is missing.

I did not see that happen in a real system. I built it on my own machine this morning, on purpose, because Anthropic's changelog says the thing that used to prevent it is gone. For Claude Opus 5.6 and Claude Sonnet 5.6, "structured outputs no longer guarantee a schema match." Your request does not change. The docs say that in rare cases the response will not match, and can come back with nothing in it.

The question is not whether the model usually matches your schema. The question is what your code does on the one response that does not.

<!--more-->

{{< note type="note" title="Written Dec 27 morning, Jakarta time" >}}
Everything marked "I ran" happened on a Linux server of mine with Python 3.14.9 and the Anthropic Python SDK 0.125.0, against a **local mock server I wrote**. I have no Anthropic API key on this machine, so I did not call the real API once. The five response shapes come from the Claude docs I read this morning, not from captured traffic, and a real response can differ from my mock. What the post shows is what the SDK and ordinary code do with those shapes. It does not show how often Claude produces them.
{{< /note >}}

## Four words, in plain language

**Structured output.** You give the API a JSON schema, which is a description of the shape you want back, for example "an object with a `name` string and a `company` string". The API then returns JSON that fits.

**Stop reason.** Every response carries a field called `stop_reason`. It says why the model stopped writing: it finished, it ran out of room, it refused, and so on. It is the first thing to read, before the content.

**Strict tool use.** The same idea for tool calls. You mark a tool as strict so its arguments must fit the tool's schema.

**Schema match.** The returned JSON has every required field, with the right types. Valid JSON is not the same thing. `{"name": "Dewi"}` is valid JSON and does not match a schema that also requires `company`.

## What Anthropic changed

The Claude changelog entry from Dec 21 says that on Claude Opus 5.6 and Claude Sonnet 5.6, the Claude Platform uses Structured Outputs v2, "a breaking change: the API no longer guarantees that a response matches your schema. This applies to JSON outputs and strict tool use." The launch note gives the API names, `claude-opus-5-6` and `claude-sonnet-5-6`.

When a response cannot match, the changelog says it "ends with a new stop reason, `schema_enforcement_failed`." For Amazon Bedrock it says you get a 400 error instead for now, "so apps need to handle both."

The troubleshooting page in the docs adds what that response looks like:

- the HTTP status is 200
- `stop_reason` is `schema_enforcement_failed` and `stop_details` is `None`
- `content` can be empty, and the JSON can be cut short or absent
- you are billed for the response

The docs call it rare: "In rare cases, a response might not match your schema." I have no number for "rare", and neither do the docs. That is the reason to write the handling once.

## The five response shapes I tested

The docs describe several ways a structured-output call can end without usable JSON. I picked the five a plain extraction job can hit:

| Case | `stop_reason` | `content` | What the docs say |
|---|---|---|---|
| ok | `end_turn` | full JSON text | Parse it |
| cut off | `max_tokens` | JSON stops mid-string | Raise `max_tokens`; the output "might be short, empty, or incomplete" |
| refusal | `refusal` | a refusal sentence | 200 status; the message "takes precedence over schema constraints" |
| no match, empty | `schema_enforcement_failed` | empty list | Discard it, send the request again |
| no match, cut | `schema_enforcement_failed` | JSON cut short | Same |

The docs give one rule for all of them: "Parse JSON output only when `stop_reason` is `end_turn`." Four of my five cases break that rule if you parse anyway.

![Table of five response shapes with their stop reason, content and what each of three handling styles does with them](/img/claude-schema-enforcement-failed-200-response-no-data-1.png)

## How I set it up

The Anthropic SDK is built on `httpx`, and `httpx` lets you swap the network layer for a function. So the real SDK runs its real parsing code, and my function plays the server. No key, no network, no cost.

```python
import json, httpx, anthropic

GOOD = '{"name": "Dewi Lestari", "company": "Acme"}'
CUT  = '{"name": "Dewi Lest'

# case name -> (stop_reason, content blocks), shaped like the docs describe
CASES = {
    "ok":             ("end_turn",                  [{"type": "text", "text": GOOD}]),
    "cut_off":        ("max_tokens",                [{"type": "text", "text": CUT}]),
    "refusal":        ("refusal",                   [{"type": "text", "text": "I can't help with that request."}]),
    "no_match_empty": ("schema_enforcement_failed", []),
    "no_match_cut":   ("schema_enforcement_failed", [{"type": "text", "text": CUT}]),
}

def handler(request: httpx.Request) -> httpx.Response:
    body = json.loads(request.content)
    stop, content = CASES[body["messages"][0]["content"]]   # the "email" is just the case name
    return httpx.Response(200, json={
        "id": "msg_mock", "type": "message", "role": "assistant",
        "model": body["model"], "content": content,
        "stop_reason": stop, "stop_sequence": None,
        "usage": {"input_tokens": 12, "output_tokens": 7},
    })

client = anthropic.Anthropic(
    api_key="mock-key-not-real", max_retries=0,
    http_client=httpx.Client(transport=httpx.MockTransport(handler)),
)
```

The first thing I printed was the SDK's view of the odd one:

```text
stop_reason returned by SDK object: 'schema_enforcement_failed' | content: []
SDK StopReason literal lists schema_enforcement_failed: False
```

Two facts in two lines. The SDK passes the new string through at runtime, so `r.stop_reason == "schema_enforcement_failed"` works. And SDK 0.125.0 does not list it among the stop reasons in its type definition, which names `end_turn`, `max_tokens`, `stop_sequence`, `tool_use`, `pause_turn`, `refusal` and `model_context_window_exceeded`. I did not run a type checker, so I cannot tell you what yours will say. I can tell you to look.

## Three handlers, five responses

Here are three common ways to read the response. The fourth way, the guard, comes after the results.

```python
# A: the first draft. Read the first block, parse it.
def naive(r):
    return json.loads(r.content[0].text)["name"]

# B: looks careful. Take the last text block, validate with pydantic.
def lenient(r):
    texts = [b.text for b in r.content if b.type == "text"]
    return Contact(**json.loads(texts[-1])).name

# C: the SDK helper that parses for you.
r = client.messages.parse(model="claude-opus-5-6", max_tokens=1024,
                          messages=[{"role": "user", "content": case}],
                          output_format=Contact)
print(r.parsed_output)
```

These are the results from one run:

| Case | A: `content[0].text` | B: last text block + pydantic | C: `messages.parse()` |
|---|---|---|---|
| ok | `'Dewi Lestari'` | `'Dewi Lestari'` | `Contact(name='Dewi Lestari', ...)` |
| cut off | `JSONDecodeError` | `JSONDecodeError` | `ValidationError` |
| refusal | `JSONDecodeError` | `JSONDecodeError` | `ValidationError` |
| no match, empty | **`IndexError`** | **`IndexError`** | **`parsed_output=None`, no error** |
| no match, cut | `JSONDecodeError` | `JSONDecodeError` | `ValidationError` |

Read the table by the kind of failure, not by the name of the exception.

Handlers A and B fail loudly on every bad case, and so does C except in that one cell. A stack trace is annoying and also honest: someone sees it. The cases that existed before the change, a cut-off answer and a refusal, were already loud in all three columns.

The only silent cell is in column C, in the "no match, empty" row. `messages.parse()` met a response with no text block and returned `parsed_output=None` without raising. The docs say the same thing in one line: "If `content` has no `text` block, `parsed_output` is `None`. Check the stop reason before you read it." The `stop_reason` was right there on the object, `schema_enforcement_failed`, and the helper did not complain.

![Diagram: four email requests go in, three come out as saved contacts, one returns parsed_output None and is skipped with no error and no log line](/img/claude-schema-enforcement-failed-200-response-no-data-2.png)

## What a silent `None` does to a job

A `None` is not an error in Python. It is a value, and the next line of code decides what it means. I ran four mock emails through `parse()`, three good and one that comes back the empty way, in the loop most people would write:

```python
saved, errors = [], 0
for email in emails:
    try:
        r = client.messages.parse(model="claude-opus-5-6", max_tokens=1024,
                                  messages=[{"role": "user", "content": email}],
                                  output_format=Contact)
        contact = r.parsed_output
        if contact:
            saved.append(contact.name)
    except Exception:
        errors += 1
print(f"saved {len(saved)} of {len(emails)}, exceptions {errors}, log lines 0")
```

```text
saved 3 of 4, exceptions 0, log lines 0
```

Three of four saved, zero exceptions, zero log lines. A monitor that watches for exceptions would call that run healthy. The job did exactly what it was written to do, which was to skip falsy values. Nothing in it was written to notice that a value was missing for a reason.

That is the whole risk in one line, and it is not specific to Claude. A function that can return "nothing" for two different reasons, "there was nothing to find" and "the call failed", will eventually be read as the first one. Here the two reasons now exist side by side: an email with no company in it, and a response that never matched the schema.

## The guard

The docs list four steps for `schema_enforcement_failed`: discard the response, send the request again from your own code, if it fails again check that the prompt and the schema ask for the same keys, and if they do, "log the request or send it to a person instead of dropping it." The guard below is those four steps plus the rule about parsing only on `end_turn`.

```python
from pydantic import BaseModel, ValidationError


class NeedsPerson(Exception):
    """Log the request and hand it to a person. Do not drop it."""


def get_structured(call, model_cls: type[BaseModel], retries: int = 1):
    """call() sends the request fresh each time and returns a Messages response."""
    last = None
    for _ in range(retries + 1):
        r = call()
        last = r.stop_reason
        if last == "end_turn":
            texts = [b.text for b in r.content if b.type == "text"]
            if not texts:
                raise NeedsPerson("end_turn but no text block")
            try:
                return model_cls.model_validate_json(texts[-1])
            except ValidationError as e:
                raise NeedsPerson(f"stopped cleanly, wrong shape: {e.error_count()} error(s)") from e
        if last == "schema_enforcement_failed":
            continue  # throw it away and send the same request again
        raise NeedsPerson(f"not parsing: stop_reason={last}")
    raise NeedsPerson(f"stop_reason={last} after {retries + 1} tries")
```

Four decisions are in those lines, and each one maps to something the docs say.

**It reads `stop_reason` before it touches `content`.** That is the docs' rule, and it removes the `IndexError` and the silent `None` at the same time.

**It retries only `schema_enforcement_failed`.** The docs say your request "is valid, so it can succeed." A cut-off answer is a different problem. Sending the same request again with the same `max_tokens` gives you the same cut. The docs' fix is a higher `max_tokens`, "about twice the output you expect, including thinking", and the changelog says thinking is always on in Sonnet 5.6, so that room is not optional. A refusal is not a glitch either. Retrying a refusal burns money and leaves the answer unchanged.

**It builds the request fresh on each try.** The docs say to leave the discarded response out of your conversation history, and, for a message thread, to send the retry "in a new create request." A `call` function that builds its own messages does that by default.

**It allows one retry, then stops.** The docs warn that sending again "might not help if the input lacks a value that your schema requires or is a case that your schema can't express." A loop that retries five times only costs more before it fails the same way.

I ran the guard against seven mock cases, with a counter on how many requests each one sent:

| Case | Result | Requests sent |
|---|---|---|
| ok | `'Dewi Lestari'` | 1 |
| cut off (`max_tokens`) | `NeedsPerson: not parsing: stop_reason=max_tokens` | 1 |
| refusal | `NeedsPerson: not parsing: stop_reason=refusal` | 1 |
| never matches | `NeedsPerson: stop_reason=schema_enforcement_failed after 2 tries` | 2 |
| flaky (first fails, second fine) | `'Dewi Lestari'` | 2 |
| clean stop, JSON missing `company` | `NeedsPerson: stopped cleanly, wrong shape: 1 error(s)` | 1 |
| clean stop, no text block | `NeedsPerson: end_turn but no text block` | 1 |

The last two rows are not in Anthropic's changelog, and I added them on purpose. A response that stops cleanly and still has the wrong shape, or no text, is the same class of failure from the caller's side. If you are going to stop trusting the API to match your schema, check the shape yourself, every time. A pydantic model costs one line.

![Flow diagram of the guard: read the stop reason first; end_turn goes to validate, schema_enforcement_failed goes to send again once, anything else goes to a person](/img/claude-schema-enforcement-failed-200-response-no-data-3.png)

## Where this hides that I did not test

The docs list places where the new stop reason looks different. I could not test these, since I have no real traffic, but each one changes what a team needs to check:

- **Amazon Bedrock:** the request "returns a 400 error or, on a stream, ends with an error", so one code path has to read a stop reason and the other an exception.
- **Batch results:** the result type is `succeeded`. A batch job that counts `succeeded` as done will count a schema failure as done.
- **OpenAI SDK compatibility:** `finish_reason` is `length`, "as at the token limit", so it looks like a cut-off answer, and a retry that raises `max_tokens` does not help.
- **Strict tool calls:** a call that does not match "is left out, with the calls after it." The docs say to run tools only when the stop reason is `tool_use`.
- **Server tools:** they "might have run already, and they can run again." A retry is not free of side effects if a tool inside the request already did something.

If your code lives in one of these places, the guard above is a start and not an answer.

{{< field-note title="Field note" >}}
This is the shape I look for in code review whenever a PHP or Python service calls an API that returns a status plus a payload. In Laravel, `Http::get()` does not throw on a 4xx or 5xx unless you add `->throw()`, and `$response->json('data')` gives you `null` when the key is missing. A `null` from that call and a `None` from `parsed_output` are the same trap in two languages: a quiet value standing in for a failure. When I read a pull request that calls an LLM, my first question is not about the prompt. It is "what line decides that this response is usable, and what happens on the line after the sad path?" I have not run the Anthropic PHP client, so everything above is Python. The stop reason is a plain string in the JSON, so the check is the same wherever you read it.
{{< /field-note >}}

## Test the sad path on purpose

The docs give a way to produce the new stop reason deliberately. You send a schema where each object must hold another one, so no JSON can match it:

```json
{
  "type": "object",
  "properties": {
    "next": { "$ref": "#" }
  },
  "required": ["next"],
  "additionalProperties": false
}
```

The docs say recursive schemas are not supported in general, "but the API accepts this one, so use it only for this test," with a short prompt and `max_tokens` of at least 1,024. They also say `content` then holds only thinking or is empty, so this test does not cover JSON that is cut short or strict tool calls. You are billed for the request like any other.

I did not run it, because it needs a real key and a real call. It is the first thing I would run on a staging key before moving a job to the new models.

## What I did and did not verify

- I verified, on one Linux host with Python 3.14.9 and SDK 0.125.0, how three handling styles react to five mock response shapes, and how the guard reacts to seven.
- I verified that SDK 0.125.0 returns the unlisted stop reason as a plain string at runtime, and that its type definition does not list it.
- I did not call the Claude API. I cannot say how often a real response ends with `schema_enforcement_failed`, what the real `content` looks like in that case, or whether a retry usually succeeds. All of that is in the docs' words, not mine.
- I did not run a type checker, the TypeScript SDK, the PHP client, Bedrock, batch jobs, streaming or strict tool calls.
- I did not test `max_tokens` guidance. The "about twice the expected output" figure is the docs' advice.
- The changelog and the docs are Anthropic's words, read on Dec 27. They can change after this post.

## Rules I would write down

- Read `stop_reason` before `content`. Parse only on `end_turn`.
- A helper that returns `None` has not told you the call worked. Find the line that reads that `None`.
- Retry a failure only when the retry changes something: a fresh request for `schema_enforcement_failed`, a bigger `max_tokens` for a cut-off.
- If the second try fails, the request goes to a log or a person, not the bin.
- Check the shape yourself. A guard that trusts the vendor's word on the schema is the guard that just lost its job.

## What you should do Monday morning

1. Find every place your code reads a model's structured answer. In a Python project: `grep -rnE "json\.loads|parsed_output|content\[0\]|\.parse\(" src/`. In a Laravel project, search for `->json(` and `json_decode(` next to your LLM client calls.
2. For each hit, write down in one line what happens when the response has an empty `content` list. If the answer is "it returns nothing and moves on", that is the bug to fix first.
3. Print `stop_reason` in your logs for every structured call, even on success. A week of logs tells you how rare "rare" is for your own traffic.
4. Add the stop-reason check in front of every parse, using the guard above or your own version. Keep the `NeedsPerson` path pointed at a place a human reads, not at a log nobody opens.
5. If you use Bedrock, make the 400 path and the stop-reason path land in the same handler.
6. Before you move a job to `claude-opus-5-6` or `claude-sonnet-5-6`, run the docs' recursive schema once on a staging key and watch what your code does. You want to see it fail on purpose before it fails at 3 a.m.
7. In batch jobs, stop counting `succeeded` as "has usable data." Count parsed, validated records.

Related pages on this site: [the AI agent operations hub](/ai-agent-operations/), [the developer tools hub](/developer-tools/) and [the start-here page](/start-here/). Two earlier posts use the same habit of asking what proof exists after a green result: [a nightly Claude Code job can exit 0 and skip the step](/blog/claude-p-exit-0-skipped-step/) and [every-turn HTTP 400 is not a dead gateway](/blog/every-turn-http-400-is-not-a-dead-gateway/). For another Anthropic change with a date on it, see [the Claude Code proxy one-path rule](/blog/claude-code-proxy-one-path-rule-january-5/).

## Further reading

{{< source href="https://claude.com/changelog/structured-outputs-v2" label="Claude changelog, Dec 21: Structured outputs change on Claude Opus 5.6 and Claude Sonnet 5.6" >}}

{{< source href="https://platform.claude.com/docs/en/build-with-claude/structured-outputs/troubleshooting" label="Claude docs: troubleshooting structured outputs, including schema_enforcement_failed" >}}

{{< source href="https://claude.com/changelog/claude-opus-5-6-and-sonnet-5-6" label="Claude changelog, Dec 21: Claude Opus 5.6 and Claude Sonnet 5.6 (API names)" >}}
