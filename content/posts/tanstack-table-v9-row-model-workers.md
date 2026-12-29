---
title: "TanStack Table v9 Worker Row Models: When You Need One"
slug: tanstack-table-v9-row-model-workers
date: 2026-07-08T07:00:00+07:00
lastmod: 2026-12-29T13:00:00+07:00
draft: false
description: "TanStack Table v9 can sort and filter in a web worker. See how long sorting 10,000 to 300,000 rows blocks the page, how the plugin works, and its limits."
answer: "Probably not yet. The worker plugin in TanStack Table v9 is marked experimental, and its own guide says not to reach for it below about 100,000 rows in the browser. In my test, sorting 10,000 rows blocked the page for 5 to 30 milliseconds, which nobody notices. At 100,000 rows it was 60 to 600 milliseconds, which people do notice. Try server-side sorting or pagination first."
topics: ["frontend", "developer-tools"]
tags: ["tanstack-table", "typescript", "web-workers", "vue", "performance-testing"]
cover: /covers/tanstack-table-v9-row-model-workers.png
seo:
  primaryQuery: "tanstack table v9"
  secondaryQueries:
    - "tanstack table web worker"
    - "tanstack table v9 worker row models"
    - "tanstack table large data performance"
---

When you click a column header in a big table, the browser sorts every row before it does anything else. While it sorts, the page cannot scroll, type or react to a click. With a small table that takes no time. With a very large one the page freezes for a moment.

A web worker is a second thread in the browser. Give it the sorting, and the page stays free. TanStack Table v9 has a plugin that does this for you.

<!--more-->

## Is TanStack Table v9 stable?

Yes. Version 9.0.0 was published on August 4, 2026, and npm lists 9.3.8 as the latest version on December 29. An earlier version of this post was written during the beta; this one replaces it. [Source: https://www.npmjs.com/package/@tanstack/table-core]

The worker part is different. Its guide starts with a warning: it is a proof of concept shipped for feedback, and its API may change or be removed in any release. The word "experimental" is in the import path. [Source: https://github.com/TanStack/table/blob/main/docs/guide/worker-row-models.md]

## How long does sorting block the page?

I built a small Vue page with `@tanstack/vue-table` 9.3.8, three columns and only 20 visible rows, so the time is sorting and not drawing. Then I sorted by name and by price, ten times per size, in headless Chromium on a small 2-core server.

| Rows in the browser | Time the page was blocked |
|---|---|
| 10,000 | 5 to 30 ms |
| 100,000 | 60 to 600 ms |
| 300,000 | 185 to 640 ms |

Sorting text was slower than sorting numbers every time. The spread is wide because this is a small shared server, so read the table as "which size starts to hurt", not as exact numbers for your laptop.

The point where it starts to hurt agrees with the guide: about 100,000 rows.

I also built the worker version. I am not publishing times for it, because in my Vue page the first sorted result did not show up until the next click. That may be my setup. It is also what "experimental" means in practice, so test that exact case before you ship it.

## What should you try before a worker?

In this order:

1. **Sort and filter on the server.** Your database is good at this and has indexes. Laravel returns 50 rows and the browser never sees the rest. In TanStack Table these are the `manualSorting`, `manualFiltering` and `manualPagination` options.
2. **Show fewer rows.** Pagination or a virtual list fixes slow drawing, which is the more common problem.
3. **Make the sort cheaper.** A date sorted as a number is faster than a date parsed from text on every comparison.
4. **Then a worker,** if all the data has to live in the browser, for example in an offline app.

## How do you set up the worker plugin?

There are three pieces. First, one file that both threads import:

```ts
// tableConfig.ts
import {
  createColumnHelper, createFilteredRowModel, createSortedRowModel,
  columnFilteringFeature, rowSortingFeature,
  filterFns, sortFns, tableFeatures,
} from '@tanstack/vue-table'
import { workerRowModelsFeature } from '@tanstack/vue-table/experimental-worker-plugin'

export const sharedFeatures = tableFeatures({
  rowSortingFeature,
  columnFilteringFeature,
  workerRowModelsFeature,
  filteredRowModel: createFilteredRowModel(),
  sortedRowModel: createSortedRowModel(),
  sortFns,
  filterFns,
})
```

Your column definitions go in this file too. Second, the worker itself:

```ts
// table.worker.ts
import { initTableWorker } from '@tanstack/vue-table/experimental-worker-plugin'
import { columns, sharedFeatures } from './tableConfig'

initTableWorker({ features: sharedFeatures, columns })
```

Third, in your page, swap the two slow steps for the worker versions:

```ts
import { createTableWorker, createWorkerRowModel } from '@tanstack/vue-table/experimental-worker-plugin'

const tableWorker = createTableWorker({
  createWorker: () =>
    new Worker(new URL('./table.worker.ts', import.meta.url), { type: 'module' }),
})

const features = {
  ...sharedFeatures,
  filteredRowModel: createWorkerRowModel(tableWorker, 'filtered'),
  sortedRowModel: createWorkerRowModel(tableWorker, 'sorted'),
}
```

The guide has the same example for React. [Source: https://github.com/TanStack/table/blob/main/docs/guide/worker-row-models.md]

## What breaks when sorting moves to a worker?

A worker cannot see your page. It only gets copies of plain data, so some things that worked before stop working:

- **Sort functions written inside a component.** A function cannot be sent to a worker. Move it into the shared file.
- **Functions that read page state,** such as the current language or the user's role. The worker does not have it. Pass the value as data.
- **Rows that are class objects.** The copy keeps the data and loses the methods.
- **Nested rows.** The plugin supports flat data only for now.
- **Filtering on the page and sorting in the worker.** The steps must move in order: filter first, then sort. Moving only the sort would skip your filter.

If the worker fails to load, the plugin logs an error and keeps the last rows on screen. The user sees a table that no longer reacts, so watch for that error in your monitoring.

## How do you know the order is still right?

Speed is worth nothing if the invoice list changes order. Sort the same rows both ways and compare the ids:

```ts
import { expect, it } from 'vitest'
import { sortRows } from './sortRows'

const rows = [
  { id: 'a', name: 'Ari', amount: 120 },
  { id: 'b', name: 'Bima', amount: null },
  { id: 'c', name: 'Ari', amount: 120 },
]

it('gives the same order after the data is copied', () => {
  const here = sortRows(rows, 'amount').map(r => r.id)
  const copied = sortRows(structuredClone(rows), 'amount').map(r => r.id)
  expect(copied).toEqual(here)
})
```

`structuredClone` makes the same kind of copy the browser makes when it sends data to a worker. Use rows with empty values and equal values, because those are the ones that move.

{{< field-note title="Field note" >}}
In Laravel and Vue admin screens, the painful table bugs are rarely the slow ones. They are the invoice list that is sorted differently for one role, or the export that uses another filter than the screen. Keep a switch that turns the worker off without a new release, and keep it until a full month of normal use has passed.
{{< /field-note >}}

## What you should do Monday morning

1. Count the rows your biggest table really loads. Under 10,000, stop here.
2. Over that, check whether the server can sort and page it instead.
3. If the data must stay in the browser, time one sort in the Performance panel on a normal laptop.
4. Only if that is over about 100 milliseconds, try the worker on one table, pinned to an exact version, behind a switch.

## Further reading

- [TanStack Table: worker row models guide](https://github.com/TanStack/table/blob/main/docs/guide/worker-row-models.md)
- [Vue Vapor Mode: how to use it, and what I measured](/blog/vue-3-6-vapor-mode-no-virtual-dom-no-rewrite/)
- [Before you adopt a beta library, prove the exit path](/blog/before-you-adopt-a-beta-library-prove-the-exit-path/)
- [Laravel and Vue SaaS notes](/laravel-vue-saas/)
