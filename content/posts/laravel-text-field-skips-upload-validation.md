---
title: "Laravel File Upload Validation Can Be Skipped: The Fix"
date: 2026-12-24T07:00:00+07:00
draft: false
slug: "laravel-text-field-skips-upload-validation"
description: "A text field with the same name as an upload could make Laravel skip your file rules. Fixed in 13.49.0 and 12.78.0. See the test and what is still open."
answer: "Update to Laravel 13.49.0 or 12.78.0. Before that, a request with a text value and a file under the same name could pass your `image` or `max` rule, because Laravel checked the text and then saved the file. One case stays open on 12.78.0: a hand-written `Validator::make($request->all())` with a nested file field."
topics: ["laravel"]
tags: ["laravel", "validation", "file-uploads", "php", "composer", "phpunit", "code-review"]
cover: /covers/laravel-text-field-skips-upload-validation.png
seo:
  primaryQuery: "laravel file upload validation bypass text field same name"
  secondaryQueries:
    - "laravel hasFile true but validation passed"
    - "laravel 12.78.0 13.49.0 failed to upload validation"
    - "laravel nullable image rule upload skipped"
---

Somewhere in your Laravel app there is an upload form with an optional file: an avatar, a receipt, an attachment. The controller does two things. It validates the request, and then it saves the file if one arrived.

```php
$request->validate(['user.avatar' => 'nullable|image']);

if ($request->hasFile('user.avatar')) {
    $request->file('user.avatar')->store('avatars');
}
```

Most of us read that as "only an image gets saved". On Laravel 12.77.0 and 13.48.0 that is not what it does. If the same request also carries a plain text value named `user`, the `image` rule never looks at the file, and the controller saves it anyway. I sent a text file through that code this morning and it came back `HTTP 200`.

The question is not whether this is a famous vulnerability. It is not, and I will show why. The question is whether the line "validation passed" in your head still means "I looked at the file".

<!--more-->

{{< note type="note" title="Written Dec 24 at about 08:30 Jakarta time" >}}
Everything marked "I ran" happened on a scratch Laravel app on a server of mine, with PHP 8.4.23 and a fake request, no web server and no browser. Laravel's own pull requests and release notes are quoted from pages I opened this morning. Laravel changes fast. If you read this later, run the test below on your own version and trust it over my table.
{{< /note >}}

## What the problem is, in plain words

A browser can send a request with two kinds of data in it: plain values (text) and files. Laravel puts both into one request object. When you call `$request->validate(...)`, it validates the plain values. When you call `$request->file(...)` or `hasFile(...)`, it reads the files.

Now take a request where a plain value and a file share a name. The address is `/profile?user=1`, and the upload is a form field called `user[avatar]`. The plain value is `user = 1`. The file is `user.avatar`. Both use the name `user`.

Laravel decided, some releases ago, that when both exist the plain value wins inside the combined data that validation reads. That is the whole setup. The pull request that fixed the nested case describes it like this:

> If a request has `?user=1` and an uploaded `user[avatar]`, then `all()` only returns the `1` and the file is gone, while `hasFile('user.avatar')` still finds it. So the code below passes validation and stores whatever was uploaded.

That is Laravel's own wording in [PR #63011](https://github.com/laravel/framework/pull/63011), closed Dec 18. Validation read a world where `user` is the number 1 and there is no avatar. The controller read a world where the avatar exists. Both are the same request.

![Validation reads user = 1 and finds no avatar. The controller asks hasFile and gets true.](/img/laravel-text-field-skips-upload-validation-2.png)

There is one more thing in that picture that matters for how scared you should be. A normal browser form does not send `user=1` and `user[avatar]` together. The 12.x pull request says so itself: "A legitimate client does not send an input value and a file under the same key, so the new failure should only affect malformed or malicious requests." The person who sends this request is someone who wrote it by hand, with `curl` or a script.

## What changed on Dec 22

Two Laravel releases came out on Dec 22, 2026. [Laravel 13.49.0](https://github.com/laravel/framework/releases/tag/v13.49.0) was published at 15:25 UTC, which is 22:25 in Jakarta. [Laravel 12.78.0](https://github.com/laravel/framework/releases/tag/v12.78.0) followed four and a half minutes later.

Their release notes list the fixes:

- 13.49.0 lists #63011 (nested files, closed Dec 18) and #62714 (the general collision check, merged Dec 22).
- 12.78.0 lists #62713, the 12.x version of the general collision check. It does not list a nested-files change.

The general collision check works like this, from the pull request body: it adds a method `Request::inputFileCollisions()` that returns the dot-notation keys where a non-empty input value hides an uploaded file. Then `$request->validate()`, `validateWithBag()`, Form Requests and the controller `ValidatesRequests` trait add a failure called `uploaded` with the message "The :attribute failed to upload." for each key.

The pull request also names a case I had to try myself: "Code that calls `Validator::make($request->all(), ...)` directly does not get this check."

The framework's advisory list on GitHub (I read the first five entries through the API this morning) has nothing newer than Dec 9, and none of those entries is about uploads. So there is no CVE and no GHSA number for this change. I am not calling it a vulnerability. It is a validation gap that Laravel closed, and some apps happened to build on it.

## One request, four versions

I created a Laravel 13 skeleton, then swapped the `laravel/framework` package between four versions with `composer require laravel/framework:<version> -W`. For each version I sent the same set of requests through Laravel's HTTP kernel in a script. The upload in the nested case is a text file named `evil.php` (content: a one-line PHP echo). Every case used a rule that should refuse it.

| # | Case | 12.77.0 | 12.78.0 | 13.48.0 | 13.49.0 |
|---|------|---------|---------|---------|---------|
| 1 | `validate()`, optional avatar, `?user=1` | 200 | 422 | 200 | 422 |
| 2 | Form Request class, same request | 200 | 422 | 200 | 422 |
| 3 | `validate()`, then `store()` | 200, file saved | 422 | 200, file saved | 422 |
| 4 | `files.*` rules, text field `files=hello` plus a 5 MB upload | 200 | 422 | 200 | 422 |
| 5 | One file, text field `file=0`, rule `required\|max:1024` | 200 | 422 | 200 | 422 |
| 6 | Hand-written `Validator::make($request->all())`, nested avatar | 200 | **200** | 200 | 422 |

![Six cases against four versions. Cases one to five pass on the older versions and are blocked on the newer ones. Case six still passes on 12.78.0.](/img/laravel-text-field-skips-upload-validation-1.png)

Here is what I read from it.

**The old versions accept everything.** In cases 1 to 5, 12.77.0 and 13.48.0 let the request through. In case 4 a 5 MB file sailed past `max:1024` (one megabyte), because the validator was looking at the text `hello` instead. In case 5 the same thing happened with the text `0` standing in for a 5 MB file.

**The new versions block with a clear message.** On 12.78.0 case 1 stops with `The user failed to upload.` On 13.49.0 the same request produces two errors: the original `The user.avatar field must be an image.` and the new `The user failed to upload.` That is different output for the same request, so if you have tests that assert exact error messages on upload fields, expect a changed message.

**12.78.0 does not list the nested fix, and still blocks case 1.** The 12.78.0 release note lists #62713 and no nested-file change. My run says the general check is enough: the request ends in 422 on 12.78.0. I would not describe 12.78.0 as "unfixed for nested files", because the run above says otherwise.

**A hand-written validator is the gap.** Case 6 on 12.78.0 returned 200 and the file was readable. On 13.49.0 case 6 was blocked, but by a different change: #63011 makes `all()` keep nested files when the input is not an array, so the image rule sees a real file. I also tried two more hand-written variants:

| Hand-written validator | 12.77.0 | 12.78.0 | 13.48.0 | 13.49.0 |
|---|---|---|---|---|
| `files.*` with text field `files=hello` | 200 | 200 | 200 | 422 |
| `file` with rule `required\|max:1024`, text `file=0` | 200 | 200 | 200 | 200 |
| `file` with rule `required\|file\|max:1024`, text `file=0` | 422 | 422 | 422 | 422 |

The last row is the one I would copy into a notes file. A rule list with `file` or `image` in front of the size rule catches the single-file version on every version I tried, with the message `The file field must be a file.` A rule list with only `max` does not.

## The part that says "optional"

One detail in case 1 is easy to miss. The rule was `nullable|image`. That is why the request got through: when validation reads `user = 1`, the field `user.avatar` is not there, and `nullable` says "fine if there is nothing". I changed the rule to `required|image` and ran the same request on 13.48.0. It came back 422 with `The user.avatar field is required.`, a confusing message for a user who attached a file, but a stop.

So the shape that bites is an **optional** upload plus a store step that checks `hasFile()` on its own. Required uploads fail for a different reason, and failing is the safe outcome here.

What happened to the saved file? On 12.77.0 and 13.48.0, case 3 returned a stored path of the form `avatars/lhU9K5...` with **no file extension**, because Laravel picks the stored name itself. I am not claiming the file can be run. I am saying that what lands on your disk is a file you did not mean to accept, and what happens next depends on what the rest of your app does with that path: an image resizer, a download link, an admin preview.

{{< field-note title="Field note" >}}
In a typical Laravel and Vue SaaS the avatar upload is rarely the one to worry about. The one to worry about is the optional "attachment" on an internal form that a few people use, built in a hurry, with a Vue component that shows a preview. Nobody owns that code path after launch. This is a pattern I look for in review, not a story about one app. When I review upload code, I do not start with the validator. I start with the line after it: what reads the stored path, and who is allowed to open it. The [Laravel and Vue SaaS page](/laravel-vue-saas/) has the longer version of how I keep those notes next to the code. My earlier Laravel checks have the same shape: one version check, one grep, one test. See the [signed URL expiry post](/blog/laravel-signed-url-expiry-two-conditions/) and the [forwarded prefix check](/blog/laravel-forwarded-prefix-link-host-check/).
{{< /field-note >}}

## A test you can paste today

You do not need to read my table to know where you are. You need one test. This is the exact test I ran on all four versions. It posts a fake text file as `user[avatar]` with `?user=1` and expects a 422.

```php {linenos=inline}
<?php

namespace Tests\Feature;

use Illuminate\Http\UploadedFile;
use Tests\TestCase;

class UploadCollisionTest extends TestCase
{
    public function test_a_text_field_with_the_same_name_does_not_hide_the_upload(): void
    {
        $notAnImage = UploadedFile::fake()->create('notes.txt', 10, 'text/plain');

        // ?user=1 is the plain text value, user[avatar] is the upload.
        $response = $this->call(
            'POST', '/profile?user=1', [], [], ['user' => ['avatar' => $notAnImage]],
            ['HTTP_ACCEPT' => 'application/json'],
        );

        $response->assertStatus(422);
    }
}
```

The route it calls is the one from the top of this post, with a store step:

```php
Route::post('/profile', function (Request $request) {
    $request->validate(['user.avatar' => 'nullable|image']);

    if ($request->hasFile('user.avatar')) {
        return ['stored' => $request->file('user.avatar')->store('avatars')];
    }

    return ['stored' => null];
});
```

Change `/profile` and the field name to one of your own optional uploads. The test result per version, from PHPUnit 12.5.50:

| Version | Result |
|---|---|
| 12.77.0 | failed: "Expected response status code [422] but received 200." |
| 12.78.0 | passed |
| 13.48.0 | failed: "Expected response status code [422] but received 200." |
| 13.49.0 | passed |

![Four cards: 12.77.0 and 13.48.0 fail with got 200, 12.78.0 and 13.49.0 pass with got 422.](/img/laravel-text-field-skips-upload-validation-3.png)

A failing test does not mean anyone attacked you. It means the check that stops the request is not in your framework yet.

## Fix it, then look for hand-written validators

The fix for the built-in paths is a framework update. Find your version first:

```bash
composer show laravel/framework | grep -E '^versions'
composer update laravel/framework
```

The first command printed `versions : * v12.78.0` on my scratch app. Your target is 12.78.0 or later on the 12 line, and 13.49.0 or later on the 13 line.

Be careful with the 13 line. The 13.49.0 release note lists 66 changes, most of them performance work and small fixes, and the 12.78.0 note lists 13. Run your whole test suite after the update, not only the upload test.

Then look for the gap I found in case 6. Search for validators that you build by hand from `$request->all()`:

```bash
grep -rnE 'Validator::make\(\$request->all\(\)' app routes
```

I ran that on my scratch app and it found the lines I wrote for this post and nothing else. Your repository may be different. Each match is a place where the new "failed to upload" check does not run on 12.78.0. For each match, do one of these:

1. Replace it with `$request->validate()` or a Form Request.
2. Put `file`, `image` or `mimes` before the size rule, as the last table showed.
3. On 12.78.0 and 13.49.0 or later, add a guard that uses the new method:

```php
$validator = Validator::make($request->all(), $rules);

abort_if($request->inputFileCollisions() !== [], 422, 'Bad upload request.');
```

I checked that `inputFileCollisions()` exists on 12.78.0 and 13.49.0 and not on 12.77.0 or 13.48.0. On a request with `?user=1` and `user[avatar]` it returned `["user"]`, and on the same request without `?user=1` it returned an empty list. I did not run the `abort_if` line inside a route, so test it in yours.

## What I did and did not verify

**Ran:** the six cases and three hand-written variants above on four exact versions, a PHPUnit test on the same four, `inputFileCollisions()` on four, a `composer show`, and the grep.

**Read, not ran:** the pull request bodies for #63011, #62713 and #62714, both release notes, and the GitHub advisory list.

**Did not do:**

- I did not run a web server or send a real HTTP request. The requests went through Laravel's HTTP kernel with a request object I built. A real server and a real `curl -F` add layers I did not exercise.
- I did not test Laravel 11 or older, and I do not know whether they have the same behavior or a fix.
- I did not check what any particular app does with a stored file after the controller.
- I did not run PHP code from the uploaded file, and I am not saying it can be run.

The PHP in this test is a static build (8.4.23) that I downloaded into a scratch folder, because this server has no PHP installed. Nothing was installed system-wide and nothing was deployed.

## Rules I would write down

- "Validation passed" means "the data the validator saw passed". It does not mean "the file I saved passed".
- Any optional upload gets a test that sends a plain value with the same name.
- A rule list for a file starts with `file`, `image` or `mimes`, then the size rule.
- Every hand-written `Validator::make($request->all())` has an owner and a reason.
- A framework update that says "validation" in a pull request gets one test of your own before you trust it.

## What you should do Monday morning

1. Run `composer show laravel/framework | grep -E '^versions'` in every Laravel repository you own. Write the version next to the repository name. Two minutes.
2. Paste the test above into one project that has an optional upload. Change the route and field name. Run it. If it fails, update the framework in a branch and run the whole suite.
3. Run the grep for `Validator::make($request->all()` in each repository. For each hit, choose fix 1, 2 or 3 above and write down who owns the code.
4. Open the controller line after every upload validator. Write down who can open the stored file and what reads it.
5. Add one sentence to your contributing notes: "Optional uploads get a same-name-collision test." More notes like this live in the [developer tools notes](/developer-tools/) and on the [start here page](/start-here/).

## Further reading

{{< source href="https://github.com/laravel/framework/pull/63011" label="Laravel PR #63011: Fix file validation bypass with non-empty input collisions on nested files" >}}

{{< source href="https://github.com/laravel/framework/pull/62713" label="Laravel PR #62713 (12.x): Fix file validation bypass with non-empty input field collisions" >}}

{{< source href="https://github.com/laravel/framework/releases/tag/v13.49.0" label="Laravel 13.49.0 release notes" >}}

{{< source href="https://github.com/laravel/framework/releases/tag/v12.78.0" label="Laravel 12.78.0 release notes" >}}
