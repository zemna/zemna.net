---
title: "The Black Friday Card Skimmer Hid Inside WebRTC. Three Checks on Your Own Checkout Page"
date: 2026-11-29T07:00:00+07:00
draft: false
slug: "webrtc-card-skimmer-three-checks-checkout-page"
description: "Five online stores ran a card-stealing script that only showed up on phone-sized checkouts and sent data over WebRTC. Three checks you can run on your own payment page, plus a small read-only script."
topics: ["frontend"]
tags: ["webrtc", "content-security-policy", "csp", "checkout", "card-skimming", "third-party-scripts", "supply-chain-security", "laravel"]
cover: /covers/webrtc-card-skimmer-three-checks-checkout-page.png
seo:
  primaryQuery: "webrtc card skimmer checkout connect-src"
  secondaryQueries:
    - "content security policy connect-src checkout page"
    - "how to list third party scripts on a payment page"
    - "webrtc data channel skimmer content security policy"
---

In the week before Black Friday, a card-stealing script sat on the checkout pages of five online stores. The researchers who found it say it only turned on for phone-sized screens, only on the checkout page, and that it sent card details out over the same kind of channel a video call uses. It was removed on Nov 24 or 25, after they reported it.

If you test your own shop on a laptop and look at the home page, the report says you would likely have seen nothing. That is the part I want you to take away. The script was built so that the usual way of checking a site would probably miss it.

If you build or maintain any page that takes a card, or even just a login, the useful question is not "does my page look fine in my browser." It is smaller and you can answer it this week: which files does the payment page load, who can change them, and what has the browser been told it is allowed to talk to? The experience-based judgment I keep coming back to is that a page is only as safe as the least-watched file it loads.

This post reads the original report, explains the attack in plain words, gives you three checks to run on your own payment or login page, and ships a small read-only script that does the mechanical part.

<!--more-->

## What the researchers found

The report is from InfoHawk, dated Nov 27, 2026. I re-read it on Nov 29 before writing this. Here is what it says, and only what it says.

- A card-skimming script was planted on the online stores of five retailers in the week before Black Friday.
- All five removed it on Nov 24 or 25, after the researchers notified them.
- The researchers watched it in action on one of the five sites, where it sent their test card's details to a third party. On the other four they did not capture live card data leaving the page.
- The script was built, they believe, to take a card number, expiry and security code, plus name, address, phone and email, as the shopper typed.
- It did this before the store checked the payment. So a card could be taken even if the order was then declined or cancelled, and nothing would look wrong to the shopper.
- They say plainly: "we do not know how many, if any, shopper details or payment credentials may have been captured."

The three ways the script got onto the stores are the part a developer should read twice.

| Route into the page | What it means in plain words |
| --- | --- |
| A marketing pixel | A tracking script the store loads from an ad-attribution vendor. The vendor's file was altered. |
| A cookie-banner setting | The banner's configuration had a link field that also held a hidden image, and that image's error handler loaded the bad code. |
| A file on the store's own CDN | The store's own content-delivery server held an altered file. |

Three different doors, one kit behind them, and by the researchers' account all of it appears to rely on the same attacker infrastructure. That is why they think other sites may be affected too.

I am not naming the retailers or the vendors here. They have all acted on the report, and the report is linked at the end if you want the names.

![Three boxes on the left, a marketing pixel, a cookie-banner setting and the retailer's own CDN file, each with a dashed arrow to one box on the right labelled your checkout page.](/img/webrtc-card-skimmer-three-checks-checkout-page-2.png)

The file that carried the loader sat outside the store's application code each time. A `git diff` of your application repository may show nothing, and your tests may pass. A plain home-page scan likely misses it too: the report says the server turned the skimmer on only for checkout pages, and only for small or touch screens.

## The attack in seven steps, in plain words

Three short definitions first, because the rest of the post depends on them.

**WebRTC** is the browser feature that lets a web page open a direct channel to another party and pass data over it. It is what makes video calls in a browser tab work. A "data channel" is the part of it that carries plain data instead of audio or video.

**CSP** (Content-Security-Policy) is a response header your server sends with a page. It tells the browser what the page is allowed to load and where it is allowed to send data. It is a seat belt, not a lock: it only works if you set it, and a long or wide list limits very little.

**connect-src** is one directive inside CSP. It limits which hosts the page's scripts may contact with ordinary web requests such as `fetch` and `XMLHttpRequest`.

Now the kit, as the report describes it:

![Seven numbered boxes in two rows. Steps 1 to 4 are ordinary web steps, step 4 is tagged as blockable by connect-src. Steps 5 to 7 are WebRTC steps tagged as outside connect-src.](/img/webrtc-card-skimmer-three-checks-checkout-page-1.png)

1. **Store page.** The loader gets onto the page through one of the three doors above.
2. **Load script.** The loader pulls the real skimmer from a cloud storage bucket.
3. **Phone only.** It runs only on small or touch screens. One of the variants ran only on the `/checkout` path.
4. **Web request.** It makes two ordinary web requests to a host with an ad-network-style name, to get relay details and to send a connection offer.
5. **WebRTC channel.** The connection opens through a relay, the same kind of relay ordinary video-call apps use, so the traffic blends in.
6. **Code comes in.** The skimmer arrives in chunks over the channel, is checked against a hash, then run.
7. **Data goes out.** At the one store where they watched it work, the card details left the same way.

Notice what the report says about where a CSP rule can help: only step 4 is an ordinary web request, which a `connect-src` rule can block. Steps 5 to 7 run over the WebRTC data channel, "outside `connect-src`."

I did not test that claim myself, but one thing I could check supports it. MDN's list of what `connect-src` controls is `fetch()`, `XMLHttpRequest`, `WebSocket`, `EventSource`, `Navigator.sendBeacon()`, the `ping` attribute on links, and `fetchLater()`. WebRTC is not on that list. So the report's statement and the reference page agree. I also did not verify whether any other CSP directive can control WebRTC traffic directly, so I am not going to tell you one exists.

## What a connect-src rule can and cannot do

The report's advice for site owners is one sentence: on every page that takes payment, set a `connect-src` rule that lists only the hosts you use. Its reasoning is that this blocks the two web requests the script needs before WebRTC opens, and "without them the skimmer never arrives, whichever file was tampered with."

That is a good property. It does not depend on you spotting the bad file, only on knowing the short list of hosts your payment page really talks to. A request to some unknown ad-looking host then fails in the browser, whichever door the loader came through.

Two limits, and the second is my inference, not the report's:

- Once code is already running over the WebRTC channel, the report says `connect-src` is not what governs that traffic. The rule protects the way in, not what happens after.
- A `connect-src` rule says nothing about *which files the page loads*. If a tampered file comes from a host you already allow, such as your own CDN, the rule may not stop the loader from running. Stopping the loader from loading is a different job, and it is the reason checks 1 and 3 below exist.

So treat the rule as one layer. The three checks are how you find out whether you have the other layers.

## The three checks

![Three rows: list every script, read the CSP header, card fields in a frame, each with a short instruction and an empty checkbox.](/img/webrtc-card-skimmer-three-checks-checkout-page-3.png)

Run these on the page that takes the payment or the login, not on the home page. If you have a staging site with a copy of the checkout, start there.

### Check 1: list every script that loads on the payment page

You want a list of every host that serves a script to this page, then a one-line answer for each: who can change that file, and does this page need it at all?

Open your payment step in the browser, wait until it finishes loading, open DevTools, and paste this into the console:

```js
// Run on the payment step after the page has finished loading.
const mine = location.hostname;
const hosts = new Set(
  performance.getEntriesByType('resource')
    .filter(e => e.initiatorType === 'script')
    .map(e => new URL(e.name).hostname)
);
[...hosts].filter(h => h !== mine).sort();
```

You get an array of host names. Every name that is not yours is a place where someone else can change what runs on your payment page.

Two limits. This shows scripts the browser loaded as script files. It does not show code that another script fetched and then ran with `eval`, which is the kind of thing step 6 describes, and over WebRTC it would not show at all. That is why the list is a starting point, not a clean bill of health.

Also, the report's advice goes further than "list them": review which tracking pixels load on pages that take payment or sign-in details, who can change those files, and whether they need to be there at all. In my experience the honest answer for many of them is "no, they could sit on the order-confirmation page instead." That is my opinion, not the report's.

### Check 2: read the Content-Security-Policy header

This tells you whether the browser has been given any limit on where the page's scripts can send data.

```bash
curl -sI https://your-shop.example/checkout | grep -i '^content-security-policy'
```

A checkout URL often redirects to the cart when you are not signed in. If `curl` gives you a redirect, use DevTools instead: Network tab, click the first request (the page itself), and read Response Headers.

There are only a few states to look for:

- **No header at all.** The browser applies no limit.
- **Report-only header only.** The name is `Content-Security-Policy-Report-Only`. MDN's wording: the policy is not enforced, it only generates reports. Nothing is blocked.
- **A header with no `connect-src`.** The browser falls back to `default-src`. If that is missing too, there is no limit on where requests can go.
- **`connect-src` set to a star, or `https:`.** That allows every host, so it limits nothing.
- **`connect-src` set to a short list of hosts you actually use.** This is the state you want.

### Check 3: are the card fields inside a payment provider's frame

Right-click the card number box and choose Inspect. Look up the tree from that input. Is it inside an `<iframe>` whose address belongs to your payment provider, or is it a plain `<input>` in your own page?

If it is inside the provider's frame, a script on your page cannot read what the shopper types, because the browser keeps the frame's contents away from the page. If it is in your page, any script on that page can read it, including a skimmer.

The report makes the same point from the other side: card fields should sit in an isolated payment frame, and third-party tags should be kept off these pages entirely.

## A small script that does the mechanical part

The three checks are easy to forget and tedious to repeat on five pages. This is a read-only script, standard library only, that looks at one page and prints what it can see for all three. It never sends anything anywhere except one `GET` to the URL you give it.

```python {linenos=inline}
#!/usr/bin/env python3
"""checkout_check.py - three checks for a page that takes payment or a login.

Usage:
  python3 checkout_check.py https://your-shop.example/checkout
  python3 checkout_check.py --headers headers.txt --html page.html --host shop.example

Read-only. It fetches one page (or reads two saved files) and prints what it sees.
It cannot see scripts that a tag manager adds after the page loads.
"""
import argparse
import re
import sys
import urllib.request
from urllib.parse import urlparse

WIDE = {"*", "https:", "http:", "data:", "blob:"}


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 checkout-check"})
    with urllib.request.urlopen(req, timeout=20) as r:
        headers = {k.lower(): v for k, v in r.getheaders()}
        html = r.read(600_000).decode("utf-8", "replace")
    return headers, html, urlparse(url).hostname or ""


def read_headers(path):
    out = {}
    for line in open(path, encoding="utf-8"):
        if ":" in line:
            k, v = line.split(":", 1)
            out[k.strip().lower()] = v.strip()
    return out


def parse_csp(value):
    d = {}
    for part in value.split(";"):
        toks = part.strip().split()
        if toks:
            d[toks[0].lower()] = toks[1:]
    return d


def check_scripts(html, host):
    srcs = re.findall(r"<script[^>]*\ssrc=[\"']([^\"']+)", html, re.I)
    inline = len(re.findall(r"<script(?![^>]*\ssrc=)[^>]*>", html, re.I))
    third = sorted({urlparse(s).hostname for s in srcs
                    if s.startswith(("http://", "https://", "//"))
                    and urlparse(s if not s.startswith("//") else "https:" + s).hostname not in (host, None)})
    print(f"CHECK 1  scripts in the HTML: {len(srcs)} with src=, {inline} inline")
    if third:
        print(f"  REVIEW  other hosts: {', '.join(third)}")
        print("          for each one, ask: who can change that file, and does this page need it?")
    else:
        print("  OK      no script from another host in the HTML (tag managers can still add some later)")


def check_csp(headers):
    enforced = headers.get("content-security-policy")
    report_only = headers.get("content-security-policy-report-only")
    print("CHECK 2  Content-Security-Policy")
    if not enforced and not report_only:
        print("  REVIEW  no CSP header: nothing limits where a script on this page can send data")
        return
    if not enforced:
        print("  REVIEW  report-only header only: it reports, it does not block")
        return
    csp = parse_csp(enforced)
    src = csp.get("connect-src", csp.get("default-src"))
    if src is None:
        print("  REVIEW  no connect-src and no default-src: requests may go to any host")
    elif WIDE & set(src):
        print(f"  REVIEW  connect-src is wide: {' '.join(src)}")
    else:
        hosts = [s for s in src if not s.startswith("'")]
        print(f"  OK      connect-src is a list: {' '.join(src)}  ({len(hosts)} host(s) + keywords)")
        if len(hosts) > 8:
            print("          long list: remove any host this page does not call")


def check_card_fields(html):
    print("CHECK 3  card fields")
    inputs = re.findall(r"<input[^>]*(?:cc-number|card[-_ ]?number|cardnumber)[^>]*>", html, re.I)
    frames = [urlparse(u).hostname or u for u in re.findall(r"<iframe[^>]*\ssrc=[\"']([^\"']+)", html, re.I)]
    if inputs:
        print(f"  REVIEW  {len(inputs)} card input(s) sit in the page itself: any script on the page can read them")
    else:
        print("  INFO    no card input in the HTML")
    if frames:
        print(f"  INFO    iframe hosts: {', '.join(sorted(set(frames)))}")
    if not inputs and not frames:
        print("          the fields may be built by JavaScript: open DevTools and inspect the card box")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url", nargs="?")
    ap.add_argument("--headers")
    ap.add_argument("--html")
    ap.add_argument("--host", default="")
    a = ap.parse_args()
    if a.url:
        headers, html, host = fetch(a.url)
        print(f"page: {a.url}")
    elif a.headers and a.html:
        headers, html, host = read_headers(a.headers), open(a.html, encoding="utf-8").read(), a.host
        print(f"files: {a.headers} + {a.html}")
    else:
        sys.exit("give a URL, or --headers and --html")
    check_scripts(html, host)
    check_csp(headers)
    check_card_fields(html)


if __name__ == "__main__":
    main()
```

It has one honest weakness: it reads the HTML your server sends. It cannot see scripts that a tag manager adds after the page loads, and it cannot see card fields built by JavaScript. For those, use the console snippet in check 1 and Inspect in check 3. If your payment step sits behind a login, save the page source and the response headers from DevTools and run it in file mode.

### Running it on made-up fixtures

I wrote three fixture pages for three imaginary shops. The domains end in `.example`, so they are not real hosts. Shop A has a short `connect-src` list and a card frame. Shop B has no CSP and a card input in the page. Shop C has `connect-src *`. Here is Shop B, the worst of them:

```text
$ python3 checkout_check.py --headers shop-b.headers --html shop-b.html --host shop.example
files: shop-b.headers + shop-b.html
CHECK 1  scripts in the HTML: 2 with src=, 1 inline
  REVIEW  other hosts: px.ad-pixel.example, tags.tag-manager.example
          for each one, ask: who can change that file, and does this page need it?
CHECK 2  Content-Security-Policy
  REVIEW  no CSP header: nothing limits where a script on this page can send data
CHECK 3  card fields
  REVIEW  1 card input(s) sit in the page itself: any script on the page can read them
```

Shop A came out with an `OK` on check 2 and an `INFO` on check 3. It still gets a `REVIEW` on check 1 for the payment provider's script, and that is fine: the line is not an accusation, it is the question you answer once and write down. Shop C came out with a `REVIEW` on `connect-src *`, and its own CDN host showed up as another host. That is deliberate. The report's third door was a file on a store's own CDN, so your own CDN belongs on the "who can change this" list.

### Running it on this site

I also ran it against the home page of this site. This site has no payment or login page, so the result is a demonstration, not an incident.

```text
$ python3 checkout_check.py https://zemna.net/
page: https://zemna.net/
CHECK 1  scripts in the HTML: 3 with src=, 4 inline
  REVIEW  other hosts: static.cloudflareinsights.com, www.googletagmanager.com
          for each one, ask: who can change that file, and does this page need it?
CHECK 2  Content-Security-Policy
  REVIEW  no CSP header: nothing limits where a script on this page can send data
CHECK 3  card fields
  INFO    no card input in the HTML
          the fields may be built by JavaScript: open DevTools and inspect the card box
```

So this site fails check 2 the same way Shop B does: it sends no CSP header. For a blog with analytics that is a lower-stakes situation than a checkout, but it shows the check is not about other people's shops. If I added a policy here, I would start in report-only mode, for the reason in the next section.

## Adding a connect-src rule without breaking the page

A CSP written from memory will break something on day one: a payment widget, an address autocomplete, a map. The safe way in is to start with the report-only header, watch what the browser says, and only then switch to the enforcing one.

Here is a Laravel middleware that sets a report-only policy. Treat the host names as placeholders and replace them with the hosts your page really uses:

```php {linenos=inline}
<?php
// app/Http/Middleware/CheckoutCsp.php
namespace App\Http\Middleware;

use Closure;
use Illuminate\Http\Request;
use Symfony\Component\HttpFoundation\Response;

class CheckoutCsp
{
    public function handle(Request $request, Closure $next): Response
    {
        $response = $next($request);

        $policy = implode('; ', [
            "default-src 'self'",
            "script-src 'self' https://js.payment-provider.example",
            "connect-src 'self' https://api.payment-provider.example",
            "frame-src https://js.payment-provider.example",
        ]);

        // Report-only first. Rename the header to
        // Content-Security-Policy once the browser console is quiet.
        $response->headers->set('Content-Security-Policy-Report-Only', $policy);

        return $response;
    }
}
```

Attach it to the payment and login routes only, so a mistake cannot break the rest of the site:

```php
use App\Http\Middleware\CheckoutCsp;

Route::get('/checkout', [CheckoutController::class, 'show'])
    ->middleware(CheckoutCsp::class);
```

Then do a real test purchase in a sandbox mode of your payment provider. Open the browser console on every step. Browsers normally print each violation there, naming the directive and the blocked host. Add the host only if you can say why the page needs it. When the console is quiet through a full test purchase, switch the header name.

A `connect-src` list that grows to twenty hosts is not doing the job. If you cannot keep the list short, that is itself the finding: the payment page is loading too much.

{{< field-note title="Field note" >}}
In a Laravel and Vue project I would give the payment and login pages their own Blade layout, without the site-wide analytics and marketing partials. Then a tag added to the main layout never reaches the checkout by default, and putting something on the payment page becomes a deliberate act with a name next to it. Every third-party file on a payment page is a standing decision someone made once and nobody has looked at since. A short list that a person reviews beats a long list a tool generated. The rule I would write into a small SaaS readme is one line: no third-party script on a page that takes a card or a password unless a named person signed for it.
{{< /field-note >}}

## What I ran, and what I did not

I read the InfoHawk report in full on Nov 29, wrote the script and three fixture shops, and ran them. I ran the script once against the home page of this site, a static blog with no payment page. I did not run anything against any store in the report. I did not load a checkout in a phone, an emulator or DevTools device mode, so I cannot say whether emulation triggers the same server behaviour as a real phone. I did not run the console snippet in a browser, and I did not test whether a `connect-src` rule blocks the step 4 requests. Those parts are the report's claims, labelled as such.

## What this post is not saying

- It is not saying any store was careless. By the report, the loader reached them through vendor files and a CDN file.
- It is not saying a CSP rule makes you safe. It is one layer, and part of this attack travels outside it.
- It is not saying how many shoppers were affected. The researchers say they do not know. If you used a card at one of those stores last week, the report's advice is to check your statements and tell your bank.

## What you should do Monday morning

Monday, Nov 30, is Cyber Monday, so the payment page is probably not the page you want to touch that day. Do the reading first and change things second.

1. Open your payment step and your login page in DevTools and run the console snippet from check 1. Write the outside hosts into a text file, and next to each one who can change that file and why this page needs it. Delete the line if you cannot answer, then talk to whoever owns that script about removing it.
2. Read the `Content-Security-Policy` header on the same page (check 2) and write down which of the five states you are in.
3. Inspect the card box (check 3). If the fields sit in your own page and not in a provider's frame, put that at the top of your list.
4. Run `checkout_check.py` on the page source and headers you saved, and keep the output next to your notes.
5. If you have no `connect-src` yet, ship the report-only middleware to the payment and login routes first, and enforce it once a full sandbox purchase is quiet.
6. Put "review third-party scripts on payment pages" in the calendar once a quarter, with a name next to it.

If this was useful, two neighbouring checks sit in the same spirit. [Laravel's log file and .env top a credential-harvesting ranking](/blog/laravel-env-log-credential-targets-three-requests/) is three requests you can run on your own site. [Does your Gmail script count?](/blog/google-workspace-ai-agents-mcp-gmail-script/) is another rule that is easy to miss until a date arrives. For more in this area see the [developer tools hub](/developer-tools/), the [Laravel and Vue SaaS hub](/laravel-vue-saas/), and the [start here page](/start-here/).

## Further reading

{{< source href="https://www.infohawk.com/news/2026-11-27-black-friday-webrtc-skimmer" label="InfoHawk: Credit card skimming scripts using WebRTC found on popular shopping sites (Nov 27, 2026)" >}}

{{< source href="https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/connect-src" label="MDN: Content-Security-Policy connect-src directive" >}}

{{< source href="https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP" label="MDN: Content Security Policy guide" >}}
