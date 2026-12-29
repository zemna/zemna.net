---
title: "OpenAI Fine-Tuning Shutdown: What Still Works After Dec 15"
date: 2026-12-15T07:00:00+07:00
draft: false
slug: "openai-fine-tuning-job-history-ends-dec-15-save-records"
description: "OpenAI ended self-serve fine-tuning on December 15, 2026. Your fine-tuned models still answer for now. See what stopped and how to find your model IDs."
answer: "OpenAI ended self-serve fine-tuning on December 15, 2026. You can no longer create jobs or look up old ones. Models you already trained keep answering through the Chat Completions and Responses APIs until their base model shuts down. Search your code for model names that start with `ft:` and check the shutdown date of each base model."
topics: ["developer-tools"]
tags: ["openai", "fine-tuning", "deprecation", "api-lifecycle", "data-export", "python", "model-ids", "maintenance"]
cover: /covers/openai-fine-tuning-job-history-ends-dec-15-save-records.png
seo:
  primaryQuery: "openai fine-tuning shutdown december 15 export jobs"
  secondaryQueries:
    - "openai fine-tuning api shutdown what to save"
    - "list openai fine-tuning jobs before shutdown"
    - "fine-tuned model id still works after fine-tuning shutdown"
---

On December 15, 2026, OpenAI will stop accepting new self-serve fine-tuning jobs and remove the Fine-tuning tab from the Platform dashboard. The deprecations page says the same date also moves the cutoff for new jobs up from January 6, 2027. That date is today.

Your fine-tuned model does not stop today. What stops is the answer to a plain question that someone on your team will ask later: which training file made this model, and which base model is it sitting on?

If your team never trained a model, close this tab. If anyone did, even once, even two years ago, this takes about twenty minutes, and the list you are about to save cannot be rebuilt later.

<!--more-->

The question is not whether the model keeps answering. It is whether anyone can still explain it.

## What the page says, in dates

I read OpenAI's [deprecations page](https://developers.openai.com/api/docs/deprecations) this morning, Dec 15, and the API reference pages it links to. This is the timeline the page gives for self-serve fine-tuning:

| Date | What the page says happens |
| --- | --- |
| May 7, 2026 | Organizations that have never run a fine-tuning job can no longer create one. |
| July 2, 2026 | Organizations that haven't run inference on a fine-tuned model in the past 60 days can no longer create training jobs. |
| Dec 15, 2026 | The self-serve fine-tuning API and the Fine-tuning tab in the Platform dashboard are no longer available. |

The page lists May 7, 2026 as the notice date for the feature. So this is not a surprise from last week. Only the last step moved closer: the page says it "moves the cutoff for new jobs up from January 6, 2027."

The page gives no hour and no time zone for Dec 15. Treat the whole day as the deadline and run the export before you start anything else.

![Timeline of self-serve fine-tuning limits: May 7, Jul 2, Dec 15, then your own base model's shutdown_date](/img/openai-fine-tuning-job-history-ends-dec-15-save-records-1.png)

## What keeps working, and what does not

There is a belief worth correcting first: "OpenAI is turning off my fine-tuned model today." The page does not say that. It says:

> You can continue to use each model ID for inference through the Chat Completions and Responses APIs until its base model shuts down.

So the model ID in your code keeps answering. What goes away is the record of how it was made. The page says: "After the shutdown, you won't be able to check job status or history in the dashboard or through the API." These paths under `/v1/fine_tuning` shut down on Dec 15:

| Endpoint | What the page says changes |
| --- | --- |
| `/jobs` and its subpaths | You can no longer create jobs, look up past jobs, or list events and checkpoints by job ID. |
| `/checkpoints/{fine_tuned_model_checkpoint}/permissions` and its subpaths | Organization owners can no longer list, grant, or revoke checkpoint access across projects through the API. Existing permissions remain in place. |
| `/alpha/graders/run` and `/alpha/graders/validate` | You can no longer run or validate standalone fine-tuning graders. |
| `/model_limits` | You can no longer retrieve training limits through the API. |

![Two columns: what stops on Dec 15 (job list, status, events, graders, limits) and what keeps working (inference with the fine-tuned model ID)](/img/openai-fine-tuning-job-history-ends-dec-15-save-records-2.png)

One more line matters for a team that plans ahead. The page says: "Fine-tuned versions of the models listed above follow the same shutdown schedule as their underlying base models." Its historical notes say fine-tuned versions of the legacy GPT models that shut down in October 2026 followed the same schedule. A fine-tuned model has two clocks: the one on its own record, and the one on its base model.

## Why the list is the part you lose

Picture a Laravel app with a line like this in `config/ai.php`:

```php
'support_model' => env('OPENAI_FT_MODEL'),
```

The value in the production `.env` is a long model name. Someone trained it a year ago. That someone has moved on. Next quarter the base model gets a retirement date, and the question lands on you: what do we retrain, on what data, and how did the old one score?

Before today you answered it by listing jobs. After today there is nothing to list. The model name in your code is only a label. The job record is what connects the label to a base model, a training file, a validation file and the result files. The page says it directly: "Save the job and file IDs together so you know which files each job used or produced."

![Four saved job fields, each pointing to the question it answers later: config name, base model clock, training data, training results](/img/openai-fine-tuning-job-history-ends-dec-15-save-records-3.png)

## Step 1: save one record per job

The page lists five steps. The first two are the ones that cannot wait: list your jobs, and save one record per job with `id`, `model` (the base model), `fine_tuned_model`, `training_file`, `validation_file` and the full `result_files` array. It adds that `fine_tuned_model` and `validation_file` can be `null`, and `result_files` can be empty.

The script below does the page's steps 1 to 4 with only the Python standard library. It saves the whole job object, not only the six fields, so you also keep `status`, `trained_tokens`, `hyperparameters`, `metadata` and the error on failed jobs. With `--files` it does step 5 too and downloads the files by ID.

```python {linenos=inline}
#!/usr/bin/env python3
"""Save every fine-tuning job record before the self-serve fine-tuning API shuts down.

Usage:  OPENAI_API_KEY=... python3 save_ft_records.py [out_dir] [--files]
Writes: out_dir/jobs.jsonl, out_dir/events/<job>.jsonl, out_dir/checkpoints/<job>.jsonl,
        out_dir/files/<file_id> (only with --files), out_dir/problems.txt
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BASE = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
KEY = os.environ["OPENAI_API_KEY"]
args = [a for a in sys.argv[1:] if not a.startswith("--")]
WANT_FILES = "--files" in sys.argv
OUT = Path(args[0] if args else "ft-export")
for sub in ("events", "checkpoints", "files"):
    (OUT / sub).mkdir(parents=True, exist_ok=True)
problems = []


def fetch(path, **params):
    url = BASE + path + ("?" + urllib.parse.urlencode(params) if params else "")
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {KEY}"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                return resp.read()
        except urllib.error.HTTPError as err:
            if err.code in (429, 500, 502, 503) and attempt < 3:
                time.sleep(2 ** attempt)
                continue
            raise


def pages(path, limit):
    """Yield every item; while has_more is true, pass the last item's id as `after`."""
    after = None
    while True:
        params = {"limit": limit}
        if after:
            params["after"] = after
        body = json.loads(fetch(path, **params))
        yield from body["data"]
        if not body.get("has_more") or not body["data"]:
            return
        after = body["data"][-1]["id"]


def dump(path, rows):
    with open(path, "w") as fh:
        for row in rows:
            fh.write(json.dumps(row, sort_keys=True) + "\n")


jobs = list(pages("/fine_tuning/jobs", 20))
dump(OUT / "jobs.jsonl", jobs)

for job in jobs:
    jid = job["id"]
    try:
        dump(OUT / "events" / f"{jid}.jsonl", pages(f"/fine_tuning/jobs/{jid}/events", 20))
        dump(OUT / "checkpoints" / f"{jid}.jsonl", pages(f"/fine_tuning/jobs/{jid}/checkpoints", 10))
    except urllib.error.HTTPError as err:
        problems.append(f"{jid}: events/checkpoints HTTP {err.code}")
    if WANT_FILES:
        ids = [job.get("training_file"), job.get("validation_file"), *job.get("result_files", [])]
        for fid in filter(None, ids):
            try:
                (OUT / "files" / fid).write_bytes(fetch(f"/files/{fid}/content"))
            except urllib.error.HTTPError as err:
                problems.append(f"{jid}: file {fid} HTTP {err.code}")

(OUT / "problems.txt").write_text("\n".join(problems) + ("\n" if problems else ""))
models = sorted({j["fine_tuned_model"] for j in jobs if j.get("fine_tuned_model")})
print(f"jobs saved: {len(jobs)}")
print(f"jobs with a fine_tuned_model: {len(models)}")
print(f"base models: {sorted({j['model'] for j in jobs})}")
print(f"problems: {len(problems)} (see {OUT}/problems.txt)")
```

Three choices in it are on purpose.

- **It pages the way the page says.** While `has_more` is `true`, it passes the last item's `id` as `after`. The page words it that way for jobs, events and checkpoints. I used the default page sizes from the reference pages (20 for jobs and events, 10 for checkpoints) because the pages I read do not state a maximum.
- **It writes a `problems.txt` instead of stopping.** One file that refuses to download should not cost you the other ninety-seven. The list of failures tells you what to chase by hand.
- **It does not delete or change anything.** Every call is a GET. If you run it twice, the second run overwrites the first with the same data.

## Step 2: run it and count

![Five-step export flow: list jobs, events and checkpoints, files, count against the dashboard, grep your code](/img/openai-fine-tuning-job-history-ends-dec-15-save-records-4.png)

Run it from a machine that has the key you use for training. If you use more than one key or organization, run it once for each and keep the folders apart.

```bash
export OPENAI_API_KEY="$(cat ~/.openai-key)"   # or however you load it
python3 save_ft_records.py ft-export-2026-12-15 --files
```

Then count. The number that matters is the one printed as `jobs saved`. Open the Fine-tuning tab one last time and compare it with what the dashboard lists. If the dashboard shows more rows than the script saved, stop and find out why before the tab disappears. A wrong key and a key from another organization look the same from the outside: a smaller number than you expected.

A saved line is one JSON object per job. The shape comes from the reference page for the list endpoint, so the field names are the ones the page documents:

```json
{"id": "ftjob-044", "model": "gpt-4o-mini-2024-07-18", "fine_tuned_model": "ft:standin:acme::044",
 "training_file": "file-train-044", "validation_file": null, "result_files": ["file-res-044"],
 "status": "succeeded", "trained_tokens": 1000, "created_at": 1790000044}
```

That line is from my stand-in server, not from a real account, and I explain below what I tested. Do not copy the model name format from it.

## Step 3: find the model IDs your code still calls

The saved file tells you which model names exist. It does not tell you which ones your apps still call. Pull the names out and search your code and env files for them:

```bash
python3 -c "
import json
for line in open('ft-export-2026-12-15/jobs.jsonl'):
    m = json.loads(line).get('fine_tuned_model')
    if m: print(m)" > model-ids.txt

grep -rnF -f model-ids.txt . --exclude-dir=node_modules --exclude-dir=.git --exclude-dir=vendor
```

`grep -F -f` reads each line of `model-ids.txt` as a plain string, so dots and colons in the names cannot break the match. A hit in `.env.example` or a config file is a live dependency. Every hit gets a row in your notes: which service, which job, which base model.

This search only covers files on the machine where you run it. A model name can also sit in a hosting panel's environment variables, a CI secret, a database settings table or a teammate's laptop. Ask in the team chat, then check the panels. A job in your export with no hit anywhere is not proof that nobody calls it.

## Step 4: read the base-model clock

Now read the base models. Count the jobs by the `model` field:

```bash
python3 -c "
import json, collections
c = collections.Counter(json.loads(l)['model'] for l in open('ft-export-2026-12-15/jobs.jsonl'))
for k, v in c.most_common(): print(v, k)"
```

Then look each base model up. The deprecations page marks `gpt-4o`, `gpt-4o-2024-08-06`, `gpt-4o-2024-11-20`, `gpt-4o-mini`, `gpt-4o-mini-2024-07-18`, `gpt-4.1`, `gpt-4.1-2025-04-14`, `gpt-4.1-mini` and `gpt-4.1-mini-2025-04-14` as Deprecated with a notice date of Oct 14, 2026 and `gpt-6-luna` as the recommended replacement. The columns I saw do not show a shutdown date for those rows, so I am not quoting one. The page tells you where to get it:

> In CI, retrieve each model by its exact ID or list models. Check `shutdown_date` for both your current model and its proposed replacement. [...] A value of `null` means OpenAI hasn't announced a shutdown date.

```bash
curl -s https://api.openai.com/v1/models/gpt-4o-mini-2024-07-18 \
  -H "Authorization: Bearer $OPENAI_API_KEY"
```

I did not run this call (see the last section). Run it for each distinct base model in your count and write the `shutdown_date` next to the model name. Then `GET /v1/models` lists the fine-tuned models your project can access, which is a second way to confirm which names are still live.

Here is what each saved field answers later, so you know why it is worth keeping:

| Field | The question it answers in six months |
| --- | --- |
| `fine_tuned_model` | Which name in my config is this job? |
| `model` | Which base model, and so which shutdown clock? |
| `training_file`, `validation_file` | Which data made it, and was it checked? |
| `result_files` | How did training go? |
| `status`, `error` | Did this job fail, and why? |
| events and checkpoints | What happened step by step, and which checkpoint did I pick? |

## Treat the files like the data they hold

The training and validation files are your examples. They can hold customer messages, support tickets, internal docs or code. That is my judgment, not a statement from the page: whatever access rule the original data had, the copy needs the same one.

- Save the export to the same place you keep other private backups, not to a shared drive and not to a Git repository.
- Do not paste the `jobs.jsonl` file into a chat or ticket for help. It names your models and files.
- If a file will not download, the page's wording is that you save the files you "need and are allowed to keep." Write down the file ID and move on.

{{< field-note title="Field note" >}}
Most of my maintenance pain on client systems has never been the shutdown itself. It is the missing why. A model name in an `.env` file, with nobody left who can say what trained it, is the same kind of problem as a cron job nobody owns, or a database column nobody can explain. You can still run it. You cannot safely change it. The fix is boring: one file per job, saved next to the code that depends on it, with the date and the owner's name. For a team with a Laravel app and a Vue front end calling one fine-tuned model, that is a `docs/ai-models.md` with five lines per model, and it is worth more than the export itself.
{{< /field-note >}}

## What I ran and what I did not

I read the deprecations page and the reference pages for listing jobs, listing events, listing checkpoints and retrieving file content on Dec 15, 2026. Every quote in this post is copied from those pages, and every date is the page's own.

I did not run anything against OpenAI. This machine has no OpenAI key, and I have no fine-tuned model of my own to export. To test the script anyway, I wrote a small local server that follows the response shape documented for the list endpoints. It held 45 jobs, so the script had to follow `has_more` and `after` across three pages. One job had 25 events (two pages) and one had 12 checkpoints (two pages). Seven jobs had `fine_tuned_model` set to `null` and an empty `result_files`, and one training file returned a 404.

Run against that stand-in, the script saved 45 jobs, 45 event files, the 12 checkpoints, 97 downloaded files and one line in `problems.txt` for the 404. The grep found the two fake model names I had planted in a test `.env.example` and a PHP config file. That tells you the paging, file writing and grep steps behave. It does not tell you that your real account returns exactly the shape the reference page documents. So the first real run is your test: read the first line of `jobs.jsonl` with your own eyes before you trust the rest.

I also did not check how long the real API stays reachable on Dec 15, or whether `/v1/files/{file_id}/content` behaves differently after the fine-tuning paths close. The page lists it under the steps to run before the shutdown, so run `--files` now.

## What you should do Monday morning

The deadline is today, so this list fits today and any other day you read it.

1. **Ask one question in your team chat:** "Has anyone here ever trained a model on OpenAI?" If the answer is no and the Fine-tuning tab is empty, you are done.
2. **Run `save_ft_records.py --files`** for each key that was used for training. Read the first line of `jobs.jsonl`.
3. **Compare the count** with the Fine-tuning tab before the tab goes.
4. **Run the grep** for every fine-tuned model name against your repos, CI settings and hosting panels.
5. **Write the five-line note** per model: name, base model, `shutdown_date`, training file, owner.
6. **Put the export somewhere private,** with the same access rule as the original data.
7. **Put the base-model check in CI,** as the page suggests: retrieve each model by ID, read `shutdown_date`, fail the build when a date appears for a model you ship.

## What this connects to

This is the same habit as the other deadline notes here: one list, one check, one name on each row. [Two Claude API Calls Stop on Nov 30](/blog/claude-api-two-calls-stop-nov-30/) covers the vendor-deadline version for another provider. If your model calls come from agents rather than app code, [AI agent operations](/ai-agent-operations/) collects the notes on keeping those runs explainable. The [developer tools hub](/developer-tools/) has the rest of the checks in this style, and [Start here](/start-here/) is the short path through the site.

## Further reading

- {{< source href="https://developers.openai.com/api/docs/deprecations" label="OpenAI deprecations page: Update to OpenAI's self-serve fine-tuning" >}}
- {{< source href="https://developers.openai.com/api/reference/resources/fine_tuning/subresources/jobs/methods/list" label="OpenAI API reference: List fine-tuning jobs" >}}
- {{< source href="https://developers.openai.com/api/reference/resources/fine_tuning/subresources/jobs/methods/list_events" label="OpenAI API reference: List fine-tuning events" >}}
- {{< source href="https://developers.openai.com/api/reference/resources/files/methods/content" label="OpenAI API reference: Retrieve file content" >}}
