---
title: "Your Vue Rules File Asks, a Check Enforces. A Fresh Project Caught Four of My Eight Planted Mistakes"
date: 2026-12-29T07:00:00+07:00
draft: false
slug: "vue-agent-rules-file-prove-the-checks"
description: "I planted eight mistakes in a fresh Vue project, one per rule teams give their coding agents. The default checks caught four. Here is the config for the rest, and a script that proves each check still works."
topics: ["frontend"]
tags: ["vue", "eslint", "vue-tsc", "ai-coding", "agents-md", "prettier", "typescript"]
cover: /covers/vue-agent-rules-file-prove-the-checks.png
seo:
  primaryQuery: "vue rules file for AI coding agents eslint"
  secondaryQueries:
    - "vue-tsc --noEmit passes with type errors"
    - "prettier-plugin-organize-imports not working vue files vue-tsc 3.4.5"
    - "eslint rules to enforce script setup and no v-html in Vue 3"
---

A team on r/vuejs recently shared the one-page rules file their coding agents read before every Vue task. No Options API. Never change a prop. Use `computed` for values you can derive. It is a good idea, and it is short enough to copy.

It also made me ask a question the page cannot answer. When the agent breaks rule three on a Friday afternoon, what turns red?

So I made a fresh Vue project with the official generator, wrote eight rules of the same kind, and planted one mistake for each. The default lint and type checks caught four. The other four went through without a word. Then I broke some of the checks on purpose, the way a normal week breaks them, and most of those breaks were silent too.

A rule that nothing checks is a wish. A check that nobody has seen fail is a wish with a green tick next to it.

<!--more-->

{{< note type="note" title="Written Dec 29 morning, Jakarta time" >}}
Everything marked "I ran" happened in scratch folders on one Linux server: a project from `create-vue` (release of Dec 10, 2026) with TypeScript, ESLint and Prettier turned on, Node v24.24.0, Vue 3.5.48, ESLint 10.17.0, eslint-plugin-vue 10.13.0, TypeScript 6.0.3. No coding agent was tested. I wrote the mistakes by hand, because the question is about the checks, not about which model makes which mistake.
{{< /note >}}

## A rules file is a request

Claude Code's own documentation is direct about this. On the page about `CLAUDE.md`, the file where you write instructions for the agent, it says:

> Claude treats CLAUDE.md files and auto memory as context. They aren't enforced configuration.

That is one tool's documentation, and I am not claiming the same sentence for every other agent. But the idea is easy to accept for any of them. You write text, a model reads the text, and most of the time it does what the text says. "Most of the time" is fine for a style preference. It is not fine for `v-html` on a comment field.

So each rule on the page needs a second home. There are three possible homes:

- **A tool can check it.** Lint, type check or format check. The rule gets a name and an exit code.
- **A tool can check part of it.** You ban the usual way of breaking the rule, and ask for a written reason when somebody needs the exception.
- **Only a person can check it.** Then say so on the page, so that nobody assumes the green tick covered it.

Most rules files I see mix all three kinds in one list. The reader cannot tell which line is protected.

## Eight rules, eight planted mistakes

These are my eight, in my words. They are ordinary Vue 3 rules, and you can swap any of them for your own.

1. New components use `<script setup>`, not the Options API.
2. A child never changes a prop, including a field inside an object prop.
3. A value you can derive uses `computed`, not `watch`.
4. Every `v-for` has a key.
5. No `v-html`.
6. No unused imports.
7. Props are typed, and callers pass the right type.
8. Styles are scoped.

For each one I wrote the smallest component that breaks it and nothing else. Two examples:

```vue
<!-- MutatesProp.vue: breaks rule 2 -->
<script setup lang="ts">
const props = defineProps<{ user: { name: string } }>()

function rename() {
  props.user.name = 'changed by the child'
}
</script>

<template>
  <button @click="rename">{{ user.name }}</button>
</template>
```

```vue
<!-- WatchForDerived.vue: breaks rule 3 -->
<script setup lang="ts">
import { ref, watch } from 'vue'

const props = defineProps<{ price: number; qty: number }>()
const total = ref(0)
watch(
  () => [props.price, props.qty],
  () => {
    total.value = props.price * props.qty
  },
  { immediate: true },
)
</script>

<template>
  <p>{{ total }}</p>
</template>
```

The first one deserves a second look. Vue stops you from replacing a prop, but for an object prop the docs say the child "**will** be able to mutate the object or array's nested properties". It works, and that is the trouble: the parent's data changes and the parent has no idea why.

The second one also works. It is just more code than one `computed` line, and it adds a second copy of a value that has to stay in step with the first.

## What a fresh project catches

I put all eight files in `src/` and ran the three checks the generated project comes with: oxlint, ESLint and `vue-tsc --build`. I ran the two linters without `--fix`, so they would only report.

| Planted mistake | Caught by default? | By what |
|---|---|---|
| Options API | no | |
| Changed a prop | yes | `vue/no-mutating-props` |
| `watch` for a derived value | no | |
| Missing `v-for` key | yes | `vue/require-v-for-key` |
| `v-html` | no | |
| Unused import | yes | `@typescript-eslint/no-unused-vars` |
| Wrong prop type | yes | `vue-tsc`, error TS2322 |
| Unscoped style | no | |

![Two lists from a fresh Vue project with eight planted mistakes. Caught: changed a prop, missing v-for key, unused import, wrong prop type. Not caught: Options API, watch for a derived value, v-html, unscoped style](/img/vue-agent-rules-file-prove-the-checks-1.png)

Four of eight. This is not a fault in the generator. Its ESLint config uses the `flat/essential` preset of eslint-plugin-vue, the smallest one, and the four things it lets through are choices, not bugs. The Options API is still valid Vue. A global style is sometimes what you want.

But it matters for the rules file. If your page has these eight lines and your project has the default config, half of your page depends on the agent being in a good mood. Of the four, `v-html` is the one I would fix before lunch. The plugin's docs say the rule exists to "reduce the risk of injecting potentially unsafe / unescaped HTML into the browser", and it lives in the `recommended` preset, two levels above the one the generator picks.

## Give the other four a check

All four can be covered with rules that already exist. This block goes at the end of `eslint.config.ts`, inside the `defineConfigWithVueTs(...)` call:

```ts
{
  name: 'app/agent-rules',
  files: ['**/*.vue'],
  rules: {
    'vue/component-api-style': ['error', ['script-setup']],
    'vue/no-v-html': 'error',
    'vue/enforce-style-attribute': ['error', { allow: ['scoped', 'module'] }],
    'no-restricted-imports': [
      'error',
      {
        paths: [
          {
            name: 'vue',
            importNames: ['watch', 'watchEffect'],
            message:
              'Use computed for derived state. A real side effect needs a disable comment with a reason.',
          },
        ],
      },
    ],
  },
},
```

Three of these are simple. The `watch` rule is the "part of it" kind from the list above. No lint rule I know of can tell whether a `watch` is doing derived state or a real side effect, such as saving a draft. So I ban the import and let people open the door with a reason:

```ts
// eslint-disable-next-line no-restricted-imports -- saves the draft to localStorage
import { ref, watch } from 'vue'
```

I ran that line and ESLint accepts it, exit 0. The good part is what it does to a review. Before, you had to notice a `watch`. Now you search for one comment and read the reason. An agent can write a bad reason, of course. That is what the person is for.

The untouched starter project passes with this block added, so the new rules did not create noise on day one. An older project will be different. Expect a long list the first time, and turn the rules on one at a time.

## Checks go quiet in ordinary ways

Now the part I care about more. Suppose you did all of the above in October. Is it still true in December? I took copies of the project and broke each one the way a normal pull request might.

### The type check that checks nothing

I replaced `vue-tsc --build` with `vue-tsc --noEmit`. Both look right in a review. With the wrong prop type still sitting in `src/`:

| Command | Result |
|---|---|
| `vue-tsc --build` | exit 2, TS2322 reported |
| `vue-tsc --noEmit -p tsconfig.app.json` | exit 2, TS2322 reported |
| `vue-tsc --noEmit` | exit 0, no output |

The reason is in the root `tsconfig.json`. The generator writes one with `"files": []` and a list of references to the real configs. TypeScript's docs call it a "solution" file and recommend it. `--build` follows the references. Plain `--noEmit` reads the root file, finds an empty list, checks zero files and reports success.

If an agent "simplifies" your script line, or you copy a script from an older repo, you get a type check that is fast, clean and empty.

### The rule that became a warning

I changed `'vue/no-v-html': 'error'` to `'warn'`. ESLint still prints the problem, and exits 0. In a CI job nobody opens a green log, so a warning there is close to silence. Running the same command with `--max-warnings 0` exits 1.

### The cleanup plugin that stopped after an update

This one is not a mistake by anybody on your team. Some projects use `prettier-plugin-organize-imports`, so that `prettier --check` also fails on messy imports. The plugin uses `vue-tsc` to read `.vue` files. On Dec 26, vue-tsc 3.4.5 came out, and its release notes say the plugin:

> does not organize the imports of `.vue` files with this version, and gives no message.

I made two copies of the project with the plugin (4.3.0) turned on. The only package I chose differently was vue-tsc. Then I added one component with imports in the wrong order and ran `prettier --check src/`:

| vue-tsc | Output | Exit |
|---|---|---|
| 3.4.4 | the file is listed, "Code style issues found in the above file" | 1 |
| 3.4.5 | "All matched files use Prettier code style!" | 0 |

![Two panels with the same files, config and command. With vue-tsc 3.4.4 the format check exits 1 and reports messy imports. With vue-tsc 3.4.5 it exits 0 and does not report them](/img/vue-agent-rules-file-prove-the-checks-2.png)

The maintainers handled this well: they named the plugin in the notes, and a fix was already open as a pull request. When I looked this morning that pull request was still open and 4.3.0 was still the newest plugin on npm. Their advice is to stay on vue-tsc 3.4.4 until then, if you use the plugin for `.vue` files. If you don't use it, the notes say there is nothing to change for `vue-tsc` alone.

The lesson is bigger than one plugin. A type checker update turned off an import rule. No one would look there, and the only sign was a sentence in the release notes.

{{< field-note title="Field note" >}}
In a Laravel and Vue SaaS the front-end checks usually sit in one CI job next to the PHP ones, and people read that job by its color. The person who set up the lint rules is often not the person who merges the dependency update six months later. That is why I want the proof inside the repo and not in somebody's memory. When the project is handed over, the next developer does not need to know the history of each rule. They run one command and see which rules are real. The [Laravel and Vue SaaS page](/laravel-vue-saas/) shows the kind of projects I have in mind.
{{< /field-note >}}

## Prove it: a script that wants to see red

A normal check asks "is my code fine?". This script asks the opposite question: "if my code were bad, would you tell me?"

Keep the planted files in `checks/planted/`, with `.txt` added to each name (`RawHtml.vue.txt`). With that ending, ESLint, vue-tsc and Prettier leave them alone on a normal day. The script copies them into `src/` for a few seconds, runs your real commands, and compares the reports with a list of what must be caught.

```js
// checks/prove-checks.mjs   usage: node checks/prove-checks.mjs
import { spawnSync } from 'node:child_process'
import { cpSync, existsSync, mkdirSync, readdirSync, rmSync } from 'node:fs'

const from = 'checks/planted'
const to = 'src/__planted__'

// The commands your pipeline really runs. Copy them, do not improve them.
const commands = {
  eslint: 'npx eslint . -f json',
  types: 'npx vue-tsc --build',
}

// file -> which check must complain, and the rule or error code it must name
const expected = {
  'OptionsApi.vue': ['eslint', 'vue/component-api-style'],
  'MutatesProp.vue': ['eslint', 'vue/no-mutating-props'],
  'WatchForDerived.vue': ['eslint', 'no-restricted-imports'],
  'MissingKey.vue': ['eslint', 'vue/require-v-for-key'],
  'RawHtml.vue': ['eslint', 'vue/no-v-html'],
  'UnusedImport.vue': ['eslint', '@typescript-eslint/no-unused-vars'],
  'UnscopedStyle.vue': ['eslint', 'vue/enforce-style-attribute'],
  'WrongPropType.vue': ['types', 'TS2322'],
}

if (existsSync(to)) {
  console.error(`${to} already exists. Look inside, then remove it yourself.`)
  process.exit(2)
}

const run = (cmd) => spawnSync(cmd, { shell: true, encoding: 'utf8', maxBuffer: 1e8 })
const hits = { eslint: [], types: [] }

try {
  mkdirSync(to)
  for (const f of readdirSync(from)) cpSync(`${from}/${f}`, `${to}/${f.replace(/\.txt$/, '')}`)

  for (const file of JSON.parse(run(commands.eslint).stdout)) {
    for (const m of file.messages) {
      if (m.severity === 2) hits.eslint.push(`${file.filePath} ${m.ruleId}`)
    }
  }
  hits.types = run(commands.types).stdout.split('\n')
} finally {
  rmSync(to, { recursive: true, force: true })
}

let bad = 0
for (const [file, [check, rule]] of Object.entries(expected)) {
  const caught = hits[check].some((l) => l.includes(`__planted__/${file}`) && l.includes(rule))
  if (!caught) bad++
  console.log(`${caught ? 'caught' : 'MISSED'}  ${file}  (${check}: ${rule})`)
}
if ([...hits.eslint, ...hits.types].some((l) => l.includes('__planted__/CleanTotal.vue'))) {
  bad++
  console.log('NOISY   CleanTotal.vue was reported, but it follows every rule')
}
console.log(bad ? `${bad} check(s) not doing their job` : 'every planted mistake was caught')
process.exit(bad ? 1 : 0)
```

![Flow of four steps: copy planted mistakes into src, run the real commands, compare with the expected rule, and turn red if one is missed](/img/vue-agent-rules-file-prove-the-checks-3.png)

Some choices in there are on purpose:

- **It checks the rule name, not only the exit code.** With eight bad files in the folder, ESLint exits 1 as long as one rule still works. The exit code alone proves almost nothing here.
- **It counts errors, not warnings.** That is how it notices a rule that somebody turned down.
- **It has one good file.** `CleanTotal.vue` follows every rule and must not be reported. Without it, a check that complains about everything would look perfect.
- **It refuses to start if its folder already exists,** so it never deletes something you put there.

The good file earned its place on my first run. I had named it `Clean.vue`, and the script printed `NOISY`: Vue's own essential rules want component names with more than one word. My example of correct code was not correct. I renamed it.

## What the script said about each break

I ran it once on the healthy project, then once on each broken copy. On this server the first full run took about six seconds.

| What I changed | Script result |
|---|---|
| Nothing | all 8 caught, exit 0 |
| Type check became `vue-tsc --noEmit` | MISSED WrongPropType, exit 1 |
| `no-v-html` turned down to `warn` | MISSED RawHtml, exit 1 |
| The `app/agent-rules` block deleted | MISSED 4 files, exit 1 |
| Import plugin with vue-tsc 3.4.4 | all 9 caught, exit 0 |
| Import plugin with vue-tsc 3.4.5 | MISSED MessyImports, exit 1 |
| `src/components/**` added to the ESLint ignore list | all 8 caught, exit 0 |

For the two plugin rows I added a ninth planted file and one more command, `npx prettier --check src/`. Prettier prints its file list on stderr, so read that stream for it.

Look at the last row, because it is a miss. I told ESLint to ignore the whole components folder, put the prop mistake in there, and `eslint .` exited 0. The script was happy too, since its own files live in `src/__planted__/`. It proves that a rule works in the folder where it plants. It does not prove that the rule reaches every folder you have. So keep reading changes to the ignore list with your own eyes, or plant a copy in a second folder.

## Where this belongs in the pipeline

You don't need it on every commit. The checks change when one of these changes:

- `package.json` or the lockfile
- `eslint.config.ts`, the Prettier config or any `tsconfig`
- the script lines in your CI file
- the rules file itself

Run it on pull requests that touch those files. Dependency update pull requests are the important ones, because that is where a check can stop working while every line of your own code stays the same.

It also gives you a better way to edit the rules file. When somebody adds a line, ask for the planted mistake in the same pull request. If they can write the mistake and a check catches it, the rule is real. If no tool can catch it, put it under a heading such as "a person checks this". That second list is useful as well. It tells the reviewer where to look, and it is usually shorter than people expect.

And tell the agent. One line in the rules file is enough: the checks folder and the lint config are not to be changed to make a task pass. That line is only a request too, so put those paths where a person must approve the change.

## What I did and did not verify

- I ran every table in this post on one server, on small files. I did not run it on a large project or a hosted CI runner.
- I did not test any coding agent, so I make no claim about how often agents break these rules.
- I tested the plugin problem with vue-tsc 3.4.4 and 3.4.5 only, with TypeScript 6.0.3. The cause comes from the maintainers' notes, not from my own debugging.
- The script uses shell commands and `/` in paths. I ran it on Linux only. On Windows you will need to adjust the path match.
- Eight rules are not a Vue style guide. They are enough to show the method.

## What you should do Monday morning

1. Open your rules file and mark each line: tool, part tool, or person. Be honest about the third group.
2. Open the root `tsconfig.json`. If it has `"files": []`, look at your type check command. It needs `--build`, or `-p` with the real config.
3. Put a `v-html` on a scratch branch and run your lint command. If it stays green, add `vue/no-v-html` as an error.
4. Search the repo for `prettier-plugin-organize-imports`. If it is there and you have `.vue` files, check the vue-tsc version in the lockfile and read the release notes linked below.
5. Create `checks/planted/` with your three most important rules, not all of them. Add the script and run it once.
6. Break one check on purpose and run it again. You want to see it go red before you trust it.
7. Run it on every pull request that touches dependencies or lint config.

The question for any rule is not whether the agent has read it. It is whether the project would still complain after two updates, one handover and a busy month.

Related pages here: [the AI agent operations hub](/ai-agent-operations/) and [the developer tools hub](/developer-tools/). Two earlier posts sit close to this one: [your type checker can now start a program from node_modules](/blog/type-checker-can-start-a-program-from-node-modules/) and [a nightly Claude Code job can exit 0 and skip the step](/blog/claude-p-exit-0-skipped-step/).

## Further reading

{{< source href="https://github.com/vuejs/language-tools/releases/tag/v3.4.5" label="vue-tsc 3.4.5 release notes (the import plugin and .vue files)" >}}

{{< source href="https://github.com/simonhaenisch/prettier-plugin-organize-imports/pull/165" label="prettier-plugin-organize-imports, pull request 165 with the fix" >}}

{{< source href="https://eslint.vuejs.org/rules/" label="eslint-plugin-vue: all rules and which preset includes them" >}}

{{< source href="https://www.typescriptlang.org/docs/handbook/project-references.html" label="TypeScript docs: project references and the solution tsconfig" >}}

{{< source href="https://code.claude.com/docs/en/memory" label="Claude Code docs: CLAUDE.md is context, not enforced configuration" >}}
