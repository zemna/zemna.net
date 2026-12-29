---
title: "Vue Vapor Mode in Vue 3.6: How to Use It, and What I Measured"
slug: "vue-3-6-vapor-mode-no-virtual-dom-no-rewrite"
date: 2026-07-11T07:00:00+07:00
lastmod: 2026-12-29T13:00:00+07:00
draft: false
description: "How to turn on Vue Vapor Mode in Vue 3.6, what it does not support, and real numbers: bundle size and speed for the same page with and without it."
answer: "Vue Vapor Mode compiles a component straight to DOM updates, with no virtual DOM. You turn it on per file with `<script setup vapor>` in Vue 3.6, which is still a release candidate (rc.21, Dec 25, 2026). In my test, selecting a row in a 5,000-row table was about 3 times faster, creating the rows was no faster, and adding one Vapor component to a normal Vue app cost about 40 KB more gzipped JavaScript."
topics: ["frontend-engineering", "vue", "saas-maintenance"]
tags: ["vue-3-6", "vapor-mode", "laravel-vue", "performance-testing", "vite"]
cover: /covers/vue-3-6-vapor-mode-no-virtual-dom-no-rewrite.png
seo:
  primaryQuery: "vue vapor mode"
  secondaryQueries:
    - "vue 3.6 vapor mode"
    - "vue vapor mode bundle size"
    - "vue no virtual dom"
---

Vue normally updates a page in two steps. It builds a light copy of the page in memory, called the virtual DOM, compares it with the previous copy, and then changes the real page where they differ. Vapor Mode skips the copy. The compiler reads your template once and writes code that changes the right spot directly.

You keep the same `.vue` files, the same `ref()` and the same template syntax. That is why people are interested: the speed idea of Solid, without leaving Vue.

<!--more-->

## Is Vue 3.6 with Vapor Mode stable yet?

Not yet. On December 29, 2026, npm lists `3.5.48` as the latest stable Vue and `3.6.0-rc.21` as the release candidate, published on December 25. The first release candidate came out in July.

The Vue team calls Vapor Mode feature-complete in 3.6 RC and recommends it for two cases for now: one performance-sensitive page inside an existing app, or a small new app built entirely with Vapor. [Source: https://github.com/vuejs/core/releases/tag/v3.6.0-rc.1]

The rc.21 changelog still lists more than a dozen Vapor fixes, for things like transitions and hydration. Pin the exact version if you try it. [Source: https://github.com/vuejs/core/releases/tag/v3.6.0-rc.21]

## How do you turn on Vapor Mode?

Install the release candidate and add one word to the component:

```bash
npm install vue@3.6.0-rc.21
```

```vue
<script setup vapor>
import { ref } from 'vue'
const count = ref(0)
</script>

<template>
  <button @click="count++">{{ count }}</button>
</template>
```

In an app you already have, you also need the plugin that lets the two kinds of component live together:

```js
import { createApp, vaporInteropPlugin } from 'vue'
import App from './App.vue'

createApp(App).use(vaporInteropPlugin).mount('#app')
```

If every component is a Vapor component, start the app with `createVaporApp(App)` and skip the plugin.

## Does Vapor Mode make the bundle smaller?

In my test, no. I built one small page (a text filter and a 1,000-row table) three ways with Vue 3.6.0-rc.21 and Vite 8.4.6, and compared the JavaScript after gzip.

| Build | JavaScript, gzipped |
|---|---|
| Normal Vue (`createApp`) | 27.9 KB |
| All Vapor (`createVaporApp`) | 28.7 KB |
| Normal app with one Vapor component and the interop plugin | 68.3 KB |

The Vapor runtime is a real piece of code too, and this page uses enough of it that nothing was saved. A single button page did come out a little smaller: 24.8 KB against 26.9 KB.

The third row matters most for an existing app. You ship both runtimes, so one Vapor component added about 40 KB. These are numbers for one tiny page on one release candidate. Build your own page before you decide.

## Is Vapor Mode faster?

For some things. I rendered a 5,000-row table with a button in every row and timed four actions in headless Chromium. Each number is the median of 30 runs, in milliseconds, on a small 2-core server.

| Action | Normal Vue | Vapor |
|---|---|---|
| Create 5,000 rows | 230 | 220 |
| Highlight one row | 4.5 | 1.4 |
| Swap two rows | 33 | 23 |
| Clear all rows | 27 | 20 |

I ran the whole test twice. On the second run, creating rows was 225 against 227, so I read that line as "no difference". Highlighting one row stayed about three times faster both times.

That matches how it works. A small change in a big list is where comparing two copies wastes the most effort. Building thousands of new rows is mostly the browser's own work, and Vapor cannot remove that.

{{< field-note title="Field note" >}}
Look at the second line again before you plan a migration. 4.5 milliseconds became 1.4. Both are far below what a person can notice. Vapor pays off when a slow screen makes many small updates to a large list, such as a live dashboard or a big editable grid. For a normal form or a 50-row table, you would add 40 KB and nobody would feel the difference.
{{< /field-note >}}

## What does not work in Vapor Mode?

The release notes list what is not supported inside a Vapor component:

- The Options API. Only `<script setup>` and template-only components work.
- `app.config.globalProperties`, so an old global like `$t` or `$filters` is not there.
- `getCurrentInstance()`, which returns `null`. Some libraries depend on it.
- `v-memo` and the `@vue:mounted` style events on elements.
- Reading `$el`, `$props` or `$slots` through a component ref.

Custom directives also use a different shape, so an existing `v-tooltip` needs its own Vapor version. And the notes warn about rough edges when you use a component library built on the virtual DOM inside a Vapor component. [Source: https://github.com/vuejs/core/releases/tag/v3.6.0-rc.1]

## Should you use it in a Laravel and Vue app now?

Use this order:

1. Find a screen that is slow, and confirm in the browser's Performance panel that the time goes to Vue updates. A slow query or 5,000 rows without pagination will not get better with Vapor.
2. Try pagination or a virtual list first. Showing 50 rows instead of 5,000 beats any renderer.
3. If the screen is still slow, move only that screen to Vapor on a branch, keep the old component file, and measure the same action before and after.
4. Keep Vapor in one clear area of the page. The Vue team also advises against mixing the two kinds in deep nesting.

To go back, delete the word `vapor` and the plugin line.

## What you should do Monday morning

1. Run `npm view vue dist-tags` to see whether 3.6 is stable by the time you read this.
2. Search your code for `getCurrentInstance`, `globalProperties` and `v-memo`. Each hit is a component that cannot move as it is.
3. Pick one slow list screen and write down one number: how long one action takes today.
4. Only then add `vapor` to that component on a branch and measure the same action again.

## Further reading

- [Vue 3.6 RC release notes: About Vapor Mode](https://github.com/vuejs/core/releases/tag/v3.6.0-rc.1)
- [TanStack Table v9 worker row models: when 100,000 rows need a worker](/blog/tanstack-table-v9-row-model-workers/)
- [What tsc and vue-tsc do with .vue files in TypeScript 7](/blog/type-checker-can-start-a-program-from-node-modules/)
- [Laravel and Vue SaaS notes](/laravel-vue-saas/)
