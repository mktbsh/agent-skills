---
name: solidjs-best-practices
description: Best practices for writing, reviewing and migrating SolidJS 2.x code (solid-js 2, @solidjs/web, @solidjs/router 2, @solidjs/vite-plugin start mode). Use whenever working with SolidJS — writing components, debugging why props or signals don't update, resolving Solid dev diagnostics such as STRICT_READ_UNTRACKED, fetching async data, or building SSR apps with server functions. Trigger on createSignal, createEffect, createMemo, createStore, createProjection, Loading, Errored, Show, For, solid-js or SolidStart, when converting React code to Solid, and when upgrading Solid 1.x code to 2.x. Supports 2.x only.
license: MIT
metadata:
  author: mktbsh
  version: "2.0.0"
---

# SolidJS 2.x Best Practices

Solid is not React, and 2.x is not 1.x. Most wrong Solid code comes from pattern-matching on one of the two, so check any API you remember against this file before using it.

## Before writing code

1. Check the installed version: `solid-js` in `package.json` or the lockfile. This skill covers **2.x only**. On 1.x, say so and do not apply these APIs to it; offer the migration below if the user wants to upgrade.
2. For anything not covered here, read the documentation shipped with the installed version. It matches the code exactly, unlike memory or web search results:
   - `node_modules/solid-js/CHEATSHEET.md`: the full public API
   - `node_modules/solid-js/skills/reactivity-diagnostics/SKILL.md`: one repair section per diagnostic code
3. For routing, SSR, server functions, forms or API routes, read [references/fullstack.md](references/fullstack.md).

Packages: reactivity, stores and control flow come from `solid-js`. DOM APIs (`render`, `hydrate`, `Portal`, `dynamic`) come from `@solidjs/web`. Set `"jsx": "preserve"` and `"jsxImportSource": "@solidjs/web"` in `tsconfig.json`, and use `@solidjs/vite-plugin`.

## Mental model

A component function runs **once**. After that, only the computations that read a changed value run again: a JSX expression, a memo, or an effect's compute function. Everything below follows from this.

```tsx
function Counter() {
  const [count, setCount] = createSignal(0);
  const doubled = () => count() * 2; // a plain function is enough to derive
  return <button onClick={() => setCount(c => c + 1)}>{doubled()}</button>;
}
```

## Reads: where tracking happens

Read reactive values in JSX, a memo, an effect's compute, or an event handler. A read at the top of a component body takes a snapshot that never updates, and dev builds report `STRICT_READ_UNTRACKED`.

```tsx
// WRONG: destructuring and top-level reads freeze the value
function BadCard({ title }: { title: string }) {
  return <h2>{title}</h2>;
}

// RIGHT
function Card(props: { title: string; price: number; qty: number }) {
  const total = () => props.price * props.qty;
  return <h2>{props.title}: {total()}</h2>;
}
```

- **Pass values to components, accessors to hooks.** `<Card title={title()} />`, not `title={title}`. `useThing(() => props.id)`, not `useThing(props.id)`.
- **Do not silence the warning with `untrack`.** The value stays stale and the only sign of it is gone. Move the read instead.
- **Seed local editable state** with a writable derived signal: `createSignal(() => props.initial)`. It resets when the source changes.
- **Callbacks of `<For>`, `<Show>` and `<Match>` are not tracking scopes.** Read their accessor arguments in the returned JSX, not at the top of the callback.
- **Handlers bind once.** Write `onClick={() => (editing() ? save() : edit())}`, not `onClick={editing() ? save : edit}`.
- Combine and split props with `merge(defaults, props)` and `omit(props, "class")`. `undefined` overrides in `merge`; it does not mean "skip".

## Writes: batched, and never during computation

```tsx
const [count, setCount] = createSignal(0);
setCount(1);
count(); // still 0: the write is queued until the microtask
flush();
count(); // 1
```

- Compute the next value from the updater (`setCount(c => c + 1)`), not from a read after a write.
- Reserve `flush()` for tests and for code that must measure the DOM right after a write.
- Do not write signals or stores in a component body, a memo or an effect's compute; dev builds throw. Write in event handlers, `onSettled` or an `action`. If the write only keeps two values in sync, derive one from the other.

## Memos

Use a plain function for cheap derivations. Use `createMemo` when the work is expensive, when many readers share it, when equality should stop propagation, or when the value is async. Memos compute eagerly; pass `{ lazy: true }` to defer until the first read.

## Effects: compute, then apply

`createEffect` takes two functions. The first tracks; the second performs the side effect, is untracked, and may return a cleanup.

```tsx
createEffect(
  () => props.roomId,
  roomId => {
    const socket = connect(roomId);
    return () => socket.close();
  }
);
```

- Read everything the effect depends on in compute and return it. A read in apply is not tracked.
- Apply runs each time compute re-runs, even for an equal value. To skip unchanged values, read a memo in compute.
- For setup and teardown at component level (the `onMount` case), use `onSettled(() => { ...; return cleanup; })`.
- Effects are for the world outside Solid: DOM APIs, subscriptions, logging. Never use one to derive state or to fetch data for rendering.

## Async data

Any computation may return a Promise or an AsyncIterable. Reads of it suspend to the nearest `<Loading>`, and errors go to the nearest `<Errored>`.

```tsx
function UserPanel(props: { id: string }) {
  const user = createMemo(() => fetchUser(props.id));
  return (
    <Errored fallback={(err, reset) => <button onClick={reset}>Retry: {String(err())}</button>}>
      <Loading fallback={<p>Loading…</p>}>
        <p class={{ stale: isPending(user) }}>{user().name}</p>
      </Loading>
    </Errored>
  );
}
```

- Read every reactive input **before the first `await`**. Later reads are not tracked.
- Never wrap a reactive read in `try/catch`: "not ready" is delivered as a throw, and catching it breaks suspension.
- `<Loading>` shows its fallback on first load and keeps the old content during a refetch. Show refetches with `isPending(() => x())`. Add `on={props.id}` when a new input should bring the fallback back.
- Place `<Loading>` around the part that needs data, not around the page chrome.
- `refresh(x)` re-asks quietly. Use `affects(x); refresh(x)` when the reload should read as pending.
- For lists from a server, use `createProjection(() => fetchTodos(), [], { key: "id" })`. It reconciles by key, so unchanged rows keep their DOM.

## Mutations

Wrap an async mutation in `action` with a generator. Optimistic writes revert by themselves when the action settles, so a failure needs no manual rollback.

```tsx
const [todos, setTodos] = createOptimisticStore(() => fetchTodos(), [] as Todo[]);

const addTodo = action(function* (todo: Todo) {
  setTodos(list => {
    list.push(todo);
  });
  yield saveTodo(todo);
  refresh(todos);
});
```

Use `yield`, not `await`, for the async steps. For a "Saving…" label, write a `createOptimistic(false)` flag inside the action.

## Stores

Use `createStore` for nested or list state. Setters receive a draft; mutate it. Reads are property accesses without a call, tracked per property.

```tsx
const [state, setState] = createStore({
  user: { name: "Alice" },
  todos: [{ id: 1, text: "Ship it", done: false }]
});

setState(s => {
  s.user.name = "Bob";
  s.todos[0].done = true;
});

// Returning a value replaces shallowly: useful to filter
setState(s => {
  s.todos = s.todos.filter(t => !t.done);
});
```

Serialize with `snapshot(state)`.

## Control flow

| Need | Use | Callback receives |
|---|---|---|
| List of entities | `<For each={xs()}>` | raw item, index accessor |
| List of primitives or positional slots | `<For each={xs()} keyed={false}>` | item accessor, plain index |
| Refetched objects with stable ids | `<For each={xs()} keyed={x => x.id}>` | item accessor, index accessor |
| N times | `<Repeat count={n()}>` | plain index |
| Condition | `<Show when={user()}>{u => u().name}</Show>` | narrowed accessor (raw value with `keyed`) |
| Several branches | `<Switch>` / `<Match when>` | same as `<Show>` |
| Order of sibling `<Loading>`s | `<Reveal>` | none |
| Component chosen at runtime | `dynamic(() => ...)` from `@solidjs/web` | none |

Do not render lists with `.map()`: it recreates every row on each change.

## Context

The context object is its own provider. Without a default, `useContext` throws when the provider is missing, so a `useX` wrapper that rethrows adds nothing.

```tsx
type Theme = { dark: Accessor<boolean>; toggle: () => void };
const ThemeContext = createContext<Theme>();

function ThemeProvider(props: ParentProps) {
  const [dark, setDark] = createSignal(false);
  return (
    <ThemeContext value={{ dark, toggle: () => setDark(d => !d) }}>
      {props.children}
    </ThemeContext>
  );
}
```

Create app state inside a provider, not at module scope. On a server, module scope is shared by all requests, so one user's state can reach another.

## DOM

- Classes: `class={["card", props.class, { active: isActive() }]}`. There is no `classList`, and hand-joined strings are unnecessary.
- Refs are callbacks and compose: `ref={[autofocus, tooltip("Save")]}`. They replace `use:` directives. The element is not attached yet when a ref runs; measure in `onSettled`.
- Attribute names are lowercase (`tabindex`), events are camelCase (`onClick`).
- Inputs are not strictly controlled. Keep typed text in a draft signal through `onInput` and commit on `onChange` or submit. Use `defaultValue` for uncontrolled fields.

## Reusable primitives

Take accessors, own the cleanup, return accessors. There are no rules of hooks, but the call needs an owner: call it from a component, a memo or `createRoot`.

```tsx
function createNow(intervalMs: Accessor<number>): Accessor<number> {
  const [now, setNow] = createSignal(Date.now());
  createEffect(intervalMs, ms => {
    const id = setInterval(() => setNow(Date.now()), ms);
    return () => clearInterval(id);
  });
  return now;
}
```

## Verify

- Lint with `eslint-plugin-solid/configs/v2`. It catches removed APIs, single-argument effects, accessors passed as props and writes in computations.
- Run the dev build and fix every `[CODE]` diagnostic at its cause. Look the code up in the diagnostics skill named above.
- In tests, call `flush()` between a write and its assertion, and create primitives inside `createRoot` or a rendered component.

## Migrating from 1.x

Nothing in the left column exists in 2.x.

| 1.x | 2.x |
|---|---|
| `solid-js/web`, `solid-js/store` | `@solidjs/web`, `solid-js` |
| `vite-plugin-solid` | `@solidjs/vite-plugin` |
| `createEffect(fn)`, `on(dep, fn)` | `createEffect(compute, apply)` |
| `onMount` | `onSettled` |
| `createResource`, `createAsync` | `createMemo(() => fetchX(id()))` or `createProjection` |
| `resource.loading`, `resource.error` | `<Loading>` / `isPending`, `<Errored>` |
| `Suspense`, `SuspenseList`, `ErrorBoundary` | `Loading`, `Reveal`, `Errored` |
| `Index` | `<For keyed={false}>` |
| `mergeProps`, `splitProps`, `unwrap` | `merge`, `omit`, `snapshot` |
| `produce`, path setters, `createMutable` | draft setters |
| `batch`, `startTransition`, `useTransition` | built in; `flush`, `action`, `isPending` |
| `createSelector` | `createProjection` |
| `<Ctx.Provider value>` | `<Ctx value>` |
| `classList`, `use:x`, `on:x`, `attr:x` | `class` object or array, `ref`, `onX`, plain attribute |

Renaming is not enough. Review every read that follows a write, every write inside a computation, and every `isPending` that replaced `.loading`: their timing changed. `isPending` reports a changing value, not every fetch.

## Review checklist

- [ ] No destructured props, and no reactive read at the top of a component or a flow callback
- [ ] No `untrack` that only hides a diagnostic
- [ ] Values passed as props, accessors passed to hooks
- [ ] Effects have compute and apply, and return a cleanup for what they open
- [ ] No effect that derives state or fetches render data
- [ ] No write during computation, and no read that expects a write to be visible already
- [ ] Async reads have a `<Loading>` and an `<Errored>` above them, and inputs are read before the first `await`
- [ ] No per-user state at module scope
- [ ] No 1.x API from the table above
