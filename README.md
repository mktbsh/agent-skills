# agent-skills

A collection of agent skills for AI coding assistants.

## Skills

### [solidjs-best-practices](./skills/solidjs-best-practices/)

Best practices for writing, reviewing and migrating SolidJS 2.x code. Solid 1.x is not supported.

**Covers:**
- Where reads are tracked, batched writes, and split compute/apply effects
- Async data with `<Loading>`, `<Errored>` and `isPending`; mutations with `action` and optimistic stores
- Draft-based stores, control flow, context, DOM bindings
- Migration table from 1.x and a review checklist
- Full-stack apps: `@solidjs/vite-plugin` start mode, router 2, server functions and their security, forms, API routes

### [evolve](./skills/evolve/)

Invoke `/evolve` to compare the current architecture with a first-principles design. Review the visual report and select one, several or all recommendations for an implementation plan. It first checks whether the tests around the scope would catch a mistake, and puts repairing them ahead of the changes that rely on them. Outcomes are remembered per repository, so later runs check whether earlier changes held and go after causes that return. `/evolve loop` also implements and commits locally, round after round, until a stop condition. Grilling is opt-in.

**Covers:**
- Architecture vocabulary: module, interface, depth, seam, adapter, leverage, locality
- Hot-spot scoping from git history and the deletion test
- Report JSON validated by `scripts/evolve.py render` and rendered into an HTML viewer with Mermaid before/after diagrams (diagrams load from a CDN; offline, their source is shown)
- Run history in `.context/evolve/`: immutable reports, an append-only ledger, and `scripts/evolve.py brief` to start the next run from them
- Domain records: `CONTEXT.md` terms and ADRs with front matter
- No dependency on other skills or plugins

### [cli-design-guideline](./skills/cli-design-guideline/)

Applies the [Command Line Interface Guidelines](https://clig.dev/) when designing or reviewing a CLI, with additions for AI agents and other non-interactive callers.

### [japanese-tech-writing](./skills/japanese-tech-writing/)

日本語の技術文書・書籍原稿の文章規範。整形、論証の構成と厳密さ、LLM っぽい表現の禁止を定める。

### [cognitive-rhythm-writing](./skills/cognitive-rhythm-writing/)

説明的な文章に緩急を設計するための規範。`japanese-tech-writing` との併用を推奨する。

### [personality-analyzer](./skills/personality-analyzer/)

チャット内のユーザー発言から HEXACO・MBTI の推定とポケモン選出を行い、YAML で出力する。

## Installation

```sh
npx skills add mktbsh/agent-skills
```

Or install a specific skill:

```sh
npx skills add mktbsh/agent-skills/skills/solidjs-best-practices
```

## License

MIT

`skills/cli-design-guideline/references/cli-guideline.md` is a modified copy of the [Command Line Interface Guidelines](https://github.com/cli-guidelines/cli-guidelines), licensed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
