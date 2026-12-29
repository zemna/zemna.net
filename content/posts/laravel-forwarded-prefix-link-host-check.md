---
title: "Laravel X-Forwarded-Prefix Bug: Wrong Host in Your Links"
date: 2026-12-09T07:00:00+07:00
draft: false
slug: "laravel-forwarded-prefix-link-host-check"
description: "A forwarded header could change the host in links that Laravel generates. Fixed in 13.46.0 and 12.76.0. Three questions tell you if you were exposed."
answer: "Update to Laravel 13.46.0 or 12.76.0, or later. Before that, an `X-Forwarded-Prefix` header could change the host in links your app creates. You were exposed only if your app trusts the proxy, the proxy passes a visitor's header on, and the link is built from the request host."
topics: ["laravel"]
tags: ["laravel", "php", "trusted-proxies", "nginx", "url-generation", "security", "composer"]
cover: /covers/laravel-forwarded-prefix-link-host-check.png
seo:
  primaryQuery: "laravel X-Forwarded-Prefix trusted proxies"
  secondaryQueries:
    - "laravel 13.46.0 TrustProxies X-Forwarded-Prefix fix"
    - "laravel url() wrong host behind proxy"
    - "laravel enforceSameOrigin userinfo redirect"
---

On Dec 7, two small pull requests were merged into Laravel's `12.x` branch. The next day, Dec 8, both shipped in Laravel 13.46.0 and in 12.76.0. One of them fixes this: a header that a visitor can send, and that your proxy may pass along, could change the **host** in the links your app generates.

Not the path. The host. A link that should say `https://app.test/...` could say `https://app.test.example.com/...`, and that is a different website.

I wanted to see that with my own eyes instead of repeating a table from a pull request. So I installed 13.45.0 and 13.46.0 into two throwaway folders, sent the same request to both, and printed the links. The results are below, with the code, so you can repeat it.

<!--more-->

The experience-based judgment I keep coming back to: the question is not whether your app is on the latest patch version, it is whether you know which headers your proxy lets a stranger set.

## What actually shipped

Two pull requests, both by the same maintainer, both merged on Dec 7 and both listed in the release notes I read on Dec 8 for [v13.46.0](https://github.com/laravel/framework/releases/tag/v13.46.0) and [v12.76.0](https://github.com/laravel/framework/releases/tag/v12.76.0):

- [#62810, "Ignore invalid X-Forwarded-Prefix values from trusted proxies"](https://github.com/laravel/framework/pull/62810). This is the one this post is mostly about.
- [#62802, "Rebuild redirect target from parsed components in `enforceSameOrigin()`"](https://github.com/laravel/framework/pull/62802). A smaller change, covered near the end.

What the pull request text says about the first one, in my words: `TrustProxies` trusts the `X-Forwarded-Prefix` header by default. Symfony, the library under Laravel's request class, puts the header's value at the start of the base URL without checking it. Laravel then puts the base URL right after the host. So if the value is not a path, such as `.example.com`, it can change the host of every URL that `url()`, `route()` and `asset()` produce. The text also says `TrustHosts` does not catch this, because the host header itself did not change.

What the pages do **not** say, and I will not guess at:

- They do not name a CVE or a security advisory ID. The branch names in the pull requests say "reported", which suggests an outside report, but I found no advisory number in the release notes or in either pull request.
- They do not say anyone used this against a real site.
- They do not say which proxies pass the header through. That depends on your setup.
- The release notes I read cover the `12.x` and `13.x` lines. I found nothing about older lines, so if you run 11.x or earlier I cannot tell you anything.

One more thing I noticed, and it is a fact about the process, not about the bug: both pull request descriptions end with a "Generated with Claude Code" line, and the commits carry a co-author trailer for it. A human maintainer merged them with tests added. I mention it because "who reviews the generated fix" is the same question your own team asks about its pull requests.

## The header, in plain words

When you put an app behind a proxy, such as nginx, a cloud load balancer or a CDN, the app no longer talks to the visitor directly. The proxy does. To tell the app what the visitor really asked for, proxies add headers that start with `X-Forwarded-`: the original host, the original protocol, the original port.

`X-Forwarded-Prefix` is the one for apps that live under a sub-path. If your app is served at `https://example.com/app/`, the proxy can say "the prefix is `/app`", and Laravel then builds links that start with `/app`.

That is a useful feature. The risk is that Laravel believes the header only because the request came from a proxy it trusts. If your proxy passes along a header a visitor typed, the visitor is now choosing a value that goes straight into your link builder.

![Three boxes in a row: a visitor sends an X-Forwarded-Prefix header, the proxy may pass it through, and Laravel trusts the proxy and uses the value in links. A bar underneath says url(), route() and asset() can print a different host.](/img/laravel-forwarded-prefix-link-host-check-1.png)

## The side-by-side run

I wanted the smallest test that uses the real framework code. No app, no web server: Laravel's own `TrustProxies` middleware, Laravel's own `UrlGenerator`, and a request I build by hand.

My host has no PHP, so I downloaded a static PHP command-line binary and Composer, then installed one version of `laravel/framework` per folder:

```bash
# PHP 8.5.8 static CLI + Composer 2.11.3, no system install needed
mkdir old new
(cd old && ../php ../composer.phar require laravel/framework:13.45.0 --no-interaction)
(cd new && ../php ../composer.phar require laravel/framework:13.46.0 --no-interaction)

# confirm what is really installed
grep -m1 "const VERSION" old/vendor/laravel/framework/src/Illuminate/Foundation/Application.php
grep -m1 "const VERSION" new/vendor/laravel/framework/src/Illuminate/Foundation/Application.php
```

The two `grep` lines printed `13.45.0` and `13.46.0`. The new folder's `TrustProxies.php` contains the new `normalizeForwardedPrefix` method and the old one does not, which is the whole change from the first pull request.

Here is the test script. It builds a request that looks like it came from a trusted proxy at `10.0.0.5` and carries an `X-Forwarded-Prefix` header, runs it through `TrustProxies`, then asks Laravel for a link.

```php {linenos=inline}
<?php
// php prefix_test.php /path/to/project   (a folder with vendor/autoload.php)
require $argv[1] . '/vendor/autoload.php';

use Illuminate\Http\Request;
use Illuminate\Http\Middleware\TrustProxies;
use Illuminate\Routing\Route;
use Illuminate\Routing\RouteCollection;
use Illuminate\Routing\UrlGenerator;

class TrustAll extends TrustProxies
{
    protected $proxies = '*';   // trust every proxy, like trustProxies(at: '*')
}

echo 'laravel/framework ' . Illuminate\Foundation\Application::VERSION . "\n";

$prefixes = ['/app', 'app', '.example.com', '@example.com', '//example.com', '/\\example.com', '/a b'];

foreach ($prefixes as $prefix) {
    $request = Request::create('http://app.test/x', 'GET', [], [], [], [
        'REMOTE_ADDR' => '10.0.0.5',
        'HTTP_X_FORWARDED_PREFIX' => $prefix,
    ]);

    $seen = null;
    (new TrustAll)->handle($request, function ($r) use (&$seen) {
        $seen = $r;
        return null;
    });

    $routes = new RouteCollection;
    $routes->add((new Route('GET', 'reset-password/{token}', fn () => 'ok'))->name('password.reset'));
    $gen = new UrlGenerator($routes, $seen);

    printf("%-16s url=%-36s route=%s\n", json_encode($prefix), $gen->to('/x'),
        $gen->route('password.reset', ['token' => 'abc']));
}
```

The results, copied from the real output of that script. The first column is the header value I sent. The other two columns are what `url('/x')` returned.

| `X-Forwarded-Prefix` sent | 13.45.0 | 13.46.0 |
| --- | --- | --- |
| `/app` | `http://app.test/app/x` | `http://app.test/app/x` |
| `app` | `http://app.testapp/x` | `http://app.test/app/x` |
| `.example.com` | `http://app.test.example.com/x` | `http://app.test/.example.com/x` |
| `@example.com` | `http://app.test@example.com/x` | `http://app.test/@example.com/x` |
| `//example.com` | `http://app.test//example.com/x` | `http://app.test/x` |
| `/\example.com` | `http://app.test/\example.com/x` | `http://app.test/x` |
| `/a b` | `http://app.test/a b/x` | `http://app.test/x` |

Read the rows from the top:

1. **`/app`** is a normal sub-path prefix. Both versions give the same link. If you serve your app under a sub-path, nothing changes for you, and the pull request says the same.
2. **`app`** has no leading slash. Old Laravel glued it onto the host and produced `app.testapp`, a made-up host. New Laravel adds the missing slash.
3. **`.example.com`** is the row that matters. In 13.45.0 the host of the link became `app.test.example.com`. Whoever controls `example.com` can create that name. In 13.46.0 the same header becomes a harmless path, `/.example.com`.
4. **`@example.com`** is a variant of the same idea. In 13.45.0 the link reads `http://app.test@example.com/x`. Everything before the `@` is a username to a browser, so the browser goes to `example.com`. In 13.46.0 it stays in the path.
5. The last three rows (`//`, a backslash, a space) are values that are not a plain path. 13.46.0 drops the whole header, and the link is just your own host.

The reset-password route printed the same pattern. With `.example.com` in 13.45.0, `route('password.reset', ['token' => 'abc'])` returned `http://app.test.example.com/reset-password/abc`. In 13.46.0 it returned `http://app.test/.example.com/reset-password/abc`.

The code in the pull request that does the work is short. It adds a missing leading slash, then checks the whole value against one pattern, and removes the header if anything fails:

```php
$prefix = trim($prefix);

if ($prefix !== '' && ! str_starts_with($prefix, '/')) {
    $prefix = '/'.$prefix;
}

if (! preg_match('#^(/[A-Za-z0-9\-._~%!$&*+;=:@]+)*/?$#D', $prefix)) {
    $request->headers->remove('X-Forwarded-Prefix');
    return;
}
```

A segment may only use URL-safe characters, so `//`, a backslash, `?`, `#`, spaces and brackets fail the pattern and the app falls back to its own base URL. That is the same rule the pull request describes.

## Three questions that tell you if you are exposed

A bug in a framework is only your bug if three things line up. This is my reading of the pull request, not a statement from the Laravel team, so treat it as a checklist for your own setup.

![A list of three questions: do you trust the proxy, does a visitor's header reach the app, and do links use the request host. Three yes answers mean update to 13.46.0 or 12.76.0 or later.](/img/laravel-forwarded-prefix-link-host-check-2.png)

**1. Does your app trust the proxy?** The fix is in `TrustProxies`, and its own title says the values come from trusted proxies. If you never configured trusted proxies, Laravel ignores forwarded headers from the proxy and this path is closed. If you did, for example with `->trustProxies(at: '*')` in `bootstrap/app.php`, it is open. I read the method in the 13.46.0 source: `trustProxies(array|string|null $at = null, ?int $headers = null)`, and the default header set includes the prefix header.

**2. Can a visitor's header reach the app?** This is the one only you can answer. nginx, for example, redefines only a couple of request headers by default and passes the rest on to the app, according to its own documentation. Other proxies have their own rules. I did not test nginx, a load balancer or a CDN here. The staging check below answers it for your setup in one request.

**3. Do your links use the request's host?** By default `url()`, `route()` and `asset()` take the host from the current request. If you call `URL::forceRootUrl(...)` with a fixed address, the generator uses that root instead. I confirmed `forceRootUrl` exists in the 13.46.0 `UrlGenerator`, but I did not test what the prefix does when it is set, so I will not claim it protects you.

Which of your links come from the request, and which do not, is worth knowing. Emails sent from a queue worker are built in a process that has no visitor request, so they use your configured app URL. Links printed in the page, in a redirect, or in a mail sent in the same web request are the ones that can follow the request's host. I did not run an email test, so I am stating that from how Laravel works, not from a measurement.

If you want to know why a link's host matters, think of a "reset your password" email. Whoever clicks it trusts the domain. A link whose host a stranger could pick is the shape a phishing page needs. The pull request does not say that, and nobody has reported it happening. That sentence is my reasoning, not a finding.

## The one-minute check on staging

Do not send crafted headers at production. Do this on a staging copy, or on a local copy behind the same proxy config.

Add a temporary route that prints two links:

```php
// routes/web.php  --  STAGING ONLY, delete after the check
Route::get('/_prefix-check', fn () => url('/x')."\n".asset('app.css')."\n");
```

Then request it with a header whose value is a name that can never resolve. The `.invalid` ending is reserved for exactly this, so the test cannot point anywhere real:

```bash
curl -s https://staging.example.com/_prefix-check \
  -H 'X-Forwarded-Prefix: .prefix-check.invalid'
```

There are three possible answers, and each one tells you something different.

| What you see | What it means |
| --- | --- |
| `https://staging.example.com.prefix-check.invalid/x` | The header reaches the app, the app trusts it, and the host changed. You are in the exposed shape. Update. |
| `https://staging.example.com/.prefix-check.invalid/x` | The header reaches the app, and the new code turned it into a path. You are on a fixed version. |
| `https://staging.example.com/x` | Either your proxy removed the header, or the app does not trust the proxy. Closed on this input. |

Remember to delete the route. If you cannot, at least restrict it to your office IP while it exists.

## What to change

The sources agree on one fix: update. Run `composer show laravel/framework` and read the `versions` line. You want 13.46.0 or later on the 13.x line, or 12.76.0 or later on the 12.x line. After `composer update laravel/framework`, run your tests, then repeat the staging check above to see the second row.

If you cannot update this week, there is a second layer that does not depend on Laravel at all: stop the header at the proxy. nginx documents that a header whose configured value is an empty string is not passed to the proxied server, so this line removes whatever the visitor sent:

```nginx
location / {
    proxy_pass http://127.0.0.1:8080;
    # An empty value means nginx does not pass this header on (see the nginx docs).
    proxy_set_header X-Forwarded-Prefix "";
}
```

I did not run that configuration. It follows the nginx documentation. And it has a cost: if you serve the app under a real sub-path and your proxy relies on the header, set it to the real prefix yourself, for example `proxy_set_header X-Forwarded-Prefix /app;`, instead of leaving it empty. Look before you change it:

```bash
grep -rn "X-Forwarded-Prefix\|X_FORWARDED_PREFIX" . \
  --include='*.conf' --include='*.php' --include='*.yml' --include='*.yaml' \
  --exclude-dir=vendor --exclude-dir=node_modules
```

If the grep prints nothing, nothing you wrote depends on the header, and dropping it at the proxy is safe to try on staging first.

## The second fix: redirects and `user:pass@`

The other pull request is about a method you call yourself. `RedirectResponse::enforceSameOrigin()` checks that a redirect target is on your own host before sending the browser there. The pull request says the check used one URL parser, while browsers read the `Location` header with a different standard, so the two could disagree about where a link points. The change rebuilds the target from the pieces that were checked: the host comes from the current request, `user:pass@` is dropped, and scheme, port, path and query come from the parsed target.

I ran the same four targets through both versions. The request was for `https://app.test/account/settings`:

```php
$r = new RedirectResponse('https://app.test');
$r->setTargetUrl($target);
$r->setRequest(Request::create('https://app.test/account/settings'));
$r->enforceSameOrigin('/fallback');
echo $r->headers->get('Location');
```

![A table of four redirect targets with the Location header from 13.45.0 and from 13.46.0. A target with user and password and a target with an uppercase host come back rewritten to the plain lowercase host in 13.46.0; an accented path is percent-encoded; a different host still falls back to the fallback path.](/img/laravel-forwarded-prefix-link-host-check-3.png)

| Target passed in | 13.45.0 | 13.46.0 |
| --- | --- | --- |
| `https://user:pw@app.test/foo` | unchanged | `https://app.test/foo` |
| `https://APP.TEST/foo` | unchanged | `https://app.test/foo` |
| `https://app.test/café` | unchanged | `https://app.test/caf%C3%A9` |
| `https://other.test/foo` | `/fallback` | `/fallback` |

This matches the table in the pull request. Two practical points:

- The framework itself does not call `enforceSameOrigin()` anywhere I looked. I searched the 13.46.0 `src` folder and found only the method's own definition. So this only matters if **your** code calls it. Run `grep -rn enforceSameOrigin app/ routes/`.
- The one behavior change you will notice is in the rare app that redirects to `https://user:pass@its-own-host/` to log a browser in with HTTP Basic auth. The pull request calls that pattern deprecated, and says the credentials are now removed. If you do that on purpose, test it.

The pull request also notes a follow-up that is **not** in this release: with `validateScheme: false`, any scheme is accepted. It says browsers do not follow `Location` headers to `javascript:` URLs, and suggests limiting the scheme to `http` and `https` later. If you pass `validateScheme: false` anywhere, read that paragraph.

{{< field-note title="Field note" >}}
URL generation is the part of a Laravel SaaS that nobody reviews, because it simply works. Nobody opens a pull request that says "check where `route()` gets its host". I have found that this kind of plumbing is where the quiet bugs live: the code is correct, and the assumption underneath it, "the header came from my proxy", is the thing that changed. This post is a measurement of two framework versions in a throwaway folder, not an incident from one of my own apps, and I did not test a full web request through nginx. For a Laravel and Vue SaaS the right-sized habit is small: know which proxy sits in front, know which `X-Forwarded-*` headers it overwrites and which it only passes along, and keep a staging route that prints two links. The [Laravel and Vue SaaS notes](/laravel-vue-saas/) collect other checks of this size.
{{< /field-note >}}

## What this post is not saying

- It is not saying your app is vulnerable. Three conditions have to hold, and only you can check the second one.
- It is not saying anyone attacked a Laravel site this way. Nothing I read reports that.
- It is not a test of nginx, a CDN or a cloud load balancer. I tested the framework's classes, in isolation, on PHP 8.5.8.
- It is not saying older Laravel lines are safe or unsafe. I did not find anything about them.
- It is not a security audit of your redirects. The `enforceSameOrigin()` change is a hardening, not a bug report.

## What you should do Monday morning

1. **Find your version.** Run `composer show laravel/framework` on each app. Write down which are below 13.46.0 on 13.x or below 12.76.0 on 12.x, and which are on a line the release notes do not mention.
2. **Find your proxy.** For each app, write down what sits in front: nginx, a load balancer, a CDN. Open its config and look for `X-Forwarded-` lines. Note which ones it sets and which it only forwards.
3. **Check whether you trust it.** Search `bootstrap/app.php` and `app/Http/Middleware` for `trustProxies` and `TrustProxies`. Write down whether it says `'*'` or a list of addresses.
4. **Run the staging check** with the `.prefix-check.invalid` header and a temporary route. Save which of the three answers you got, with the date.
5. **Update on staging first.** After `composer update laravel/framework`, run your tests, repeat the check, and expect the second row.
6. **Grep for the two things that behave differently:** `X-Forwarded-Prefix` in your proxy and app config, and `enforceSameOrigin` in your own code. Test any hit.
7. **Open one real link.** Trigger one password reset or one invitation on staging and read the host in the link before you click. It takes a minute and it checks the part nobody reads.

If you like checks of this size, [a signed link that outlives its expiry under two conditions](/blog/laravel-signed-url-expiry-two-conditions/) and [a Livewire update that can skip route middleware](/blog/livewire-update-skips-route-middleware-three-questions/) use the same "version check plus one grep" shape. Yesterday's note on [a Linux bug that lets another user take your port](/blog/linux-tcp-port-takeover-check-your-kernel/) is a different layer with the same lesson: the safe place to find out is a copy you control. The [developer tools notes](/developer-tools/) and [start here](/start-here/) collect the rest.

## Further reading

{{< source href="https://github.com/laravel/framework/pull/62810" label="Laravel pull request #62810: Ignore invalid X-Forwarded-Prefix values from trusted proxies" >}}

{{< source href="https://github.com/laravel/framework/pull/62802" label="Laravel pull request #62802: Rebuild redirect target from parsed components in enforceSameOrigin()" >}}

{{< source href="https://github.com/laravel/framework/releases/tag/v13.46.0" label="laravel/framework v13.46.0 release notes (Dec 8, 2026)" >}}

{{< source href="https://github.com/laravel/framework/releases/tag/v12.76.0" label="laravel/framework v12.76.0 release notes (Dec 8, 2026)" >}}

{{< source href="https://nginx.org/en/docs/http/ngx_http_proxy_module.html" label="nginx proxy module: proxy_set_header and empty header values" >}}
