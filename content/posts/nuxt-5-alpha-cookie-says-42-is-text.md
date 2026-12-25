---
title: "A Cookie That Says 42 Is Now Text in Nuxt 5 Alpha. I Ran One Request on Two Versions"
date: 2026-12-25T07:00:00+07:00
draft: false
slug: "nuxt-5-alpha-cookie-says-42-is-text"
description: "In the Nuxt 5 alpha, useCookie stops guessing types: a cookie holding 42 is the text 42 and false is truthy. I sent the same request to Nuxt 4.7.1 and 5.0.0-alpha.1, and listed what changes and what fixes it."
topics: ["frontend"]
tags: ["nuxt", "nuxt-5", "usecookie", "vue", "ssr", "typescript", "upgrade"]
cover: /covers/nuxt-5-alpha-cookie-says-42-is-text.png
seo:
  primaryQuery: "nuxt 5 useCookie string serializer json"
  secondaryQueries:
    - "nuxt 5 alpha useCookie returns string instead of number"
    - "nuxt useCookie false is truthy string"
    - "nuxt 4 to 5 upgrade useCookie serializer json"
---

Somewhere in your Nuxt app there is a cookie that holds a number. A visit counter, a page size, a "step 3 of 5" marker. The code reads it and adds one.

```ts
const n = useCookie('n')
const next = n.value + 1
```

On Nuxt 4, if the browser sends `n=42`, `next` is `43`. On the Nuxt 5 alpha, the same request gives `next` the value `"421"`. Not an error, not a warning. A string, glued to a 1.

The same thing happens to `flag=false`. In Nuxt 4 you get the boolean `false`. In the alpha you get the text `"false"`, and `if (flag.value)` is true.

Nothing in your code changed. The cookie did not change either. What changed is a guess that `useCookie` used to make for you. The question is not whether this is a bug (it is a documented, intended change). The question is whether your code relies on that guess without knowing it, and how long it takes you to find out.

<!--more-->

{{< note type="note" title="Written Dec 25 at about 09:00 Jakarta time" >}}
Everything marked "I ran" happened on two scratch Nuxt apps on a server of mine: Nuxt 4.7.1 (npm `latest`) and Nuxt 5.0.0-alpha.1 (npm `alpha`), Node v26.12.1, server render only. I did not open a browser, so I did not test the client side of `useCookie`. Nuxt 5 is an alpha and its own release notes say it will change. If you read this later, run the short check below on your own version and trust it over my tables.
{{< /note >}}

## What changed, in plain words

A cookie is just text on the wire. The browser sends `n=42`, and nothing in that header says whether 42 is a number or the two characters "4" and "2".

Until now, Nuxt filled that gap by running `JSON.parse` on every cookie you read. `42` parses as a number, `false` as a boolean, `{"a":1}` as an object, so you got a number, a boolean and an object back. That is handy when Nuxt wrote the cookie itself. It is surprising when somebody else wrote it. The Nuxt 5 alpha.1 release notes put it this way:

> Until now, `useCookie` tried to parse every cookie as JSON. If another service set a cookie that happened to be valid JSON, you'd get a number or an object back where you expected a string. Now `useCookie` reads and writes plain strings, and you opt in to anything else

The upgrade guide gives the same reason: cookies from outside the Nuxt app that were valid JSON by accident were always parsed as JSON values. It also says the change is enforced at the TypeScript level, so a non-string cookie needs `serializer: 'json'` or your own `encode` and `decode`.

The change landed in Nuxt pull request #36999, merged on Dec 22, and shipped in `v5.0.0-alpha.1` on Dec 23 (a GitHub prerelease, published 22:04 UTC). On npm, `latest` is still 4.7.1 and the `alpha` tag points at 5.0.0-alpha.1. So nothing here touches a normal install today. This is about the day you try the alpha, or the day Nuxt 5 goes stable.

The same release notes carry a warning that matters for how much weight to give any of this: "We're still at the alpha stage, so expect (unintentional) bugs, and more (intentional) breaking changes..." I read that as: do not build on the exact details, build a check that tells you when they move.

## One request, two versions

I wrote a page that reads four cookies and prints what it got. The same file went into both apps.

```vue
<script setup>
const n = useCookie('n')
const flag = useCookie('flag')
const prefs = useCookie('prefs')
const name = useCookie('name')
const out = {
  n: { type: typeof n.value, value: n.value, plusOne: n.value + 1 },
  flag: { type: typeof flag.value, value: flag.value, branch: flag.value ? 'truthy' : 'falsy' },
  prefs: { type: typeof prefs.value, theme: prefs.value?.theme ?? null },
  name: { type: typeof name.value, value: name.value },
}
</script>
<template>
  <pre id="out">{{ JSON.stringify(out) }}</pre>
</template>
```

Then I built both apps with `nuxt build`, started each server, and sent one request to `/read` with this header, the way another service (or your Laravel backend) would have set it:

```text
Cookie: n=42; flag=false; prefs=%7B%22theme%22%3A%22dark%22%7D; name=Ana
```

Here is what came back.

| Cookie sent | Nuxt 4.7.1 | Nuxt 5.0.0-alpha.1 |
| --- | --- | --- |
| `n=42` | number `42`, and `n + 1` is `43` | string `"42"`, and `n + 1` is `"421"` |
| `flag=false` | boolean `false`, branch is falsy | string `"false"`, branch is truthy |
| `prefs={"theme":"dark"}` | object, `theme` is `dark` | string, there is no `theme` (my script printed `null`) |
| `name=Ana` | string `"Ana"` | string `"Ana"` |

The last row is the reassuring one. A cookie that was always text is still text. The rows that move are the ones where the value looked like something else.

![Table of one request sent to Nuxt 4.7.1 and Nuxt 5.0.0-alpha.1: n=42 becomes text, flag=false becomes truthy text, prefs becomes text, name=Ana is unchanged](/img/nuxt-5-alpha-cookie-says-42-is-text-1.png)

{{< note type="warning" title="The dangerous row is the second one" >}}
`"false"` is a non-empty string, so it is truthy. Code like `if (flag.value) showBanner()` quietly starts doing the opposite of what it did. A number turned into a string at least tends to look wrong on screen. A boolean turned into a string does not.
{{< /note >}}

## The one-line fix, and the shared version of it

The release notes give the opt-in: pass `serializer: 'json'` and Nuxt parses the cookie the way it used to. I added a second page that did exactly that for the same three cookies, and sent the same request to both versions.

```ts
const n = useCookie('n', { serializer: 'json' })
const flag = useCookie('flag', { serializer: 'json' })
const prefs = useCookie('prefs', { serializer: 'json' })
```

Both versions returned the same thing: `n` a number (`n + 1` is `43`), `flag` a boolean `false`, `prefs` an object with `theme` set to `dark`. So the opt-in does what the guide says for cookies that were written as plain JSON values.

If you have many of these, the alpha adds `createUseCookie`, which builds a composable with that default. I put it in `app/composables/useJsonCookie.ts` and read the same cookies through it:

```ts
export const useJsonCookie = createUseCookie({ serializer: 'json' })
```

It gave the same result as the inline option: number, boolean, object. One thing I did not try: the pull request body also shows `useJsonCookie('raw', { serializer: 'string' })` to opt one cookie back out. I read it, I did not run it.

## The part that needs a second look: quotes

There is one sentence in the release notes that is easy to skim: "Nuxt 4 stored strings like `'42'` or `'true'` with quotes around them, and those quotes are now part of the value."

I tested the write side too. A third page sets three cookies during server render:

```ts
const seen = useCookie('seen')
const ok = useCookie('ok')
const lang = useCookie('lang')
seen.value = '42'
ok.value = 'true'
lang.value = 'en'
```

These are the `Set-Cookie` values each version sent back.

| Page sets | Nuxt 4.7.1 sends | Nuxt 5.0.0-alpha.1 sends |
| --- | --- | --- |
| `seen = '42'` | `seen=%2242%22` | `seen=42` |
| `ok = 'true'` | `ok=%22true%22` | `ok=true` |
| `lang = 'en'` | `lang=en` | `lang=en` |

`%22` is a URL-encoded quote mark. Nuxt 4 wrapped the text `42` in quotes so that, when it read the cookie back, `JSON.parse` would return the string `"42"` and not the number 42. Nuxt 5 does not need that trick, so it writes `42`.

That is a good change. It has one consequence worth a calendar entry: the two versions disagree about each other's cookies. I fed each version the cookies the other one had written:

| Who wrote it | Who read it | `seen` | `ok` |
| --- | --- | --- | --- |
| Nuxt 4 (`%2242%22`) | Nuxt 5 alpha | string `"42"` with the quote marks inside, four characters | string `"true"` with quote marks |
| Nuxt 5 alpha (`42`) | Nuxt 4 | number `42` | boolean `true` |

![Diagram: Nuxt 4 writes seen=%2242%22 and Nuxt 5 alpha writes seen=42; each version reads the other's cookie differently](/img/nuxt-5-alpha-cookie-says-42-is-text-2.png)

If a user already has `seen=%2242%22` in their browser from your Nuxt 4 site and then lands on a Nuxt 5 build, `seen.value === '42'` is false. The value is `'"42"'`. The same applies if you run both versions side by side for a while, for example a canary behind a load balancer, where one build writes a cookie and the other reads it.

The upgrade guide says this too, and it ships a drop-in answer: a `useLegacyCookie` made with `createUseCookie` and custom `decode` and `encode` functions that reproduce the Nuxt 4 behavior. I pasted the guide's code as written into `app/composables/useLegacyCookie.ts` and ran it on the alpha.

| Cookie | Read with `useLegacyCookie` on the alpha |
| --- | --- |
| `seen=%2242%22` (from Nuxt 4) | string `"42"`, the string Nuxt 4 meant |
| `ok=%22true%22` (from Nuxt 4) | string `"true"` |
| `seen=42` (from Nuxt 5) | number `42` |
| `ok=true` (from Nuxt 5) | boolean `true` |
| `n=42; flag=false; prefs={...}` (outside) | number, boolean, object |

So the legacy composable gives you back the Nuxt 4 behavior, including the guess you were trying to leave behind: a plain `42` written by Nuxt 5 is read as a number again. Treat it as a bridge for the weeks when old cookies are still around, not as the end state.

{{< field-note title="Field note" >}}
The usual layout of a Laravel and Vue SaaS is two writers on one domain: the Laravel backend sets some cookies (locale, a consent flag, a feature toggle, a counter) and the JavaScript front end sets others. The release notes describe the same thing as "another service" setting a cookie, and this change is aimed at exactly that setup, because the front end used to guess types for cookies it did not write. I have not seen this break a production app: Nuxt 5 is an alpha and mine are not on it. What I would do is write the contract down before upgrading: which cookie names exist, who writes each one, and what type the reader expects. Then the upgrade becomes a list, not a search. The [Laravel and Vue SaaS page](/laravel-vue-saas/) has the kind of project where this setup is normal.
{{< /field-note >}}

## What TypeScript caught and what it did not

The release notes say TypeScript will point at the places that need the opt-in. I checked that with a fourth page in the alpha app, installing `typescript` and `vue-tsc` and running `nuxt typecheck`.

```vue
<script setup lang="ts">
const user = useCookie('user', { default: () => ({ score: 0 }) })
const prefs = useCookie('prefs')
const theme = prefs.value?.theme
const n = useCookie('n')
const next = n.value + 1
const flag = useCookie('flag')
const label = flag.value ? 'on' : 'off'
</script>
```

It reported three errors:

- line 2: the `default` that returns an object no longer fits a plain cookie (`No overload matches this call`),
- line 4: `Property 'theme' does not exist on type 'string'`,
- line 6: `'n.value' is possibly 'null' or 'undefined'`.

![Four lines of a typed page: three flagged by nuxt typecheck, the boolean condition on line 8 not flagged](/img/nuxt-5-alpha-cookie-says-42-is-text-3.png)

It reported nothing on line 8, the `flag.value ? 'on' : 'off'` line. That is the dangerous row from the first table. TypeScript sees a string in a condition, which is legal, so the checker cannot tell you that `"false"` is now truthy. Line 6 only complained about `null`, not about adding a number to a string, because `string + number` is valid TypeScript.

I did not run the same file against Nuxt 4's types, so I cannot say what the old version reported. The useful point is narrower: the type checker finds object-shaped cookies well, and finds boolean-shaped cookies badly. The boolean ones need a test.

## A check you can run in two minutes

For the test, I wanted something a junior can read in one pass and put into CI. It sends one request with two cookies and asserts the type that comes back.

```js
// contract.mjs  usage: node contract.mjs http://127.0.0.1:3000 number|string
const [base, expected] = process.argv.slice(2)
const res = await fetch(`${base}/read`, { headers: { cookie: 'n=42; flag=false' } })
const html = await res.text()
const out = JSON.parse(html.match(/<pre id="out">([\s\S]*?)<\/pre>/)[1].replaceAll('&quot;', '"'))
const wantFlag = expected === 'number' ? 'boolean' : 'string'
const problems = []
if (out.n.type !== expected) problems.push(`n is ${out.n.type}, wanted ${expected}`)
if (out.flag.type !== wantFlag) problems.push(`flag is ${out.flag.type}, wanted ${wantFlag}`)
if (problems.length) { console.log('FAIL', problems.join('; ')); process.exit(1) }
console.log('PASS', `n is ${out.n.type}, flag is ${out.flag.type}`)
```

I ran it four times, once for each version with the right expectation and once with the wrong one:

```text
[Nuxt 4.7.1 expects number]            exit=0 PASS n is number, flag is boolean
[Nuxt 4.7.1 expects string]            exit=1 FAIL n is number, wanted string; flag is boolean, wanted string
[Nuxt 5.0.0-alpha.1 expects string]    exit=0 PASS n is string, flag is string
[Nuxt 5.0.0-alpha.1 expects number]    exit=1 FAIL n is string, wanted number; flag is string, wanted boolean
```

The two failures are the point: a check that has never failed has not proven it can. Point it at a page of your own that reads a real cookie, keep the expectation in the file, and it will tell you the day an alpha, a patch or a dependency bump moves the behavior again. Because the release notes themselves say more breaking changes are coming, I would keep it until Nuxt 5 is stable.

## Find the places that read cookies

Before any test, you need to know which lines read a cookie at all. This `grep` prints every `useCookie(` call that does not mention `serializer` on the same line:

```bash
grep -rnE "useCookie\(" app --include=*.vue --include=*.ts | grep -v "serializer"
```

On my Nuxt 4 test app it printed the nine plain reads and writes from `read.vue` and `write.vue`. On the alpha app it printed those plus the four `useCookie` lines of the typed page. The pages that already passed `serializer: 'json'` were left out, which is what I wanted.

It is a blunt tool. A call whose options sit on the next line will be listed even if it has a serializer, and a cookie read through `document.cookie` or a plain `useRequestHeaders` call will not be listed at all. Use it to build the list, then read each hit and ask three questions:

1. Does anything do arithmetic on the value (`+`, `-`, comparison with a number)?
2. Does anything use it as a condition (`if`, `?`, `&&`)?
3. Does anything read `.something` or index into it, as if it were an object?

A "yes" to any of them is a line to cover with the opt-in or with the contract check.

## What I did and did not verify

I did:

- Read the `v5.0.0-alpha.1` release body and the upgrade-guide section on `useCookie`, and quoted them above.
- Install Nuxt 4.7.1 and 5.0.0-alpha.1 into separate folders, build both, and send the same requests to both servers.
- Run the opt-in, `createUseCookie`, and the guide's legacy decoder on the alpha.
- Run `nuxt typecheck` on the alpha.

I did not:

- Test a browser. Server render only, so client-side reads and `document.cookie` behavior are untested.
- Run the alpha on a real project, with real modules or Nitro v2 code.
- Check that every other change in the alpha.1 notes (islands, content security policy, build cache) is safe for your app. They are separate questions.
- Claim this is a bug. The notes call it a deliberate change.

The GitHub search I ran this morning for issues and pull requests mentioning `useCookie` that were created since Dec 23 returned nine items, all pull requests already closed, among them the release pull requests and the docs and refactor pull requests behind this change. I found no open bug report about it. That is a note about Dec 25 morning, not a promise.

## Rules I would write down

- A cookie you did not write yourself is text until you say otherwise. Name the type at the place you read it.
- Booleans in cookies are the risky ones: the string `"false"` is truthy, and the type checker will not warn you.
- If two versions of a site can write and read the same cookie, test both directions. Mine disagreed in both.
- For an alpha, keep a small contract test next to the upgrade branch. It costs a few lines and it lets you stop reading release notes line by line.

## What you should do Monday morning

1. Run the `grep` above on your Nuxt app and write the list of hits in a note. If it prints nothing, you can stop here.
2. For each hit, answer the three questions (arithmetic, condition, object access). Mark every "yes".
3. Add `serializer: 'json'` to the marked lines, or create a shared composable with `createUseCookie` if there are many.
4. Check where users already have cookies saved by your current Nuxt 4 site. If you set strings that look like numbers or booleans (`'42'`, `'true'`), read the guide's `useLegacyCookie` and decide how long you need it.
5. Put the contract check into CI on the upgrade branch. Watch it fail once on purpose before you trust it.
6. Stay on `latest` for production. The alpha's own notes say more breaking changes are coming; read the next alpha's cookie section before you move.

Related pages on this site: [the developer tools hub](/developer-tools/) and [the start-here page](/start-here/). The Laravel version of the same habit, one request sent to several versions, is in [the post on a text field that skips upload validation](/blog/laravel-text-field-skips-upload-validation/). For another small Vue-side upgrade check, see [the Vue patch Teleport and Transition SSR retest](/blog/vue-patch-teleport-transition-ssr-retest/).

## Further reading

{{< source href="https://github.com/nuxt/nuxt/releases/tag/v5.0.0-alpha.1" label="Nuxt v5.0.0-alpha.1 release notes (string cookies, $cookie, createUseCookie)" >}}

{{< source href="https://nuxt.com/docs/5.x/getting-started/upgrade#usecookie-stores-values-as-strings" label="Nuxt 5 upgrade guide: useCookie stores values as strings" >}}

{{< source href="https://github.com/nuxt/nuxt/pull/36999" label="Nuxt PR #36999: extract $cookie util and createUseCookie" >}}
