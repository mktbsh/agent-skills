# フルスタック構成（Solid 2.x）

ルーティング、SSR、サーバー関数、フォーム、API ルートを扱うときに読む。

## 目次

- [構成の選択](#構成の選択)
- [セットアップ](#セットアップ)
- [ルーティング](#ルーティング)
- [データ取得](#データ取得)
- [サーバー関数](#サーバー関数)
- [ミューテーションとフォーム](#ミューテーションとフォーム)
- [API ルートとミドルウェア](#api-ルートとミドルウェア)
- [SSR の注意点](#ssr-の注意点)
- [よくある落とし穴](#よくある落とし穴)

## 構成の選択

Solid 2.x では、`@solidjs/vite-plugin` の **start mode** が SolidStart に代わるアプリケーション層になる。
エントリの生成、開発サーバー、ビルド、ストリーミング SSR、サーバー関数をプラグインが担う。

`@solidjs/start` は 2.x 系でも `solid-js` 1.9 を peer dependency に要求する。
パッケージのバージョン番号が同じ「2」でも Solid 2.x では使えない。
既存プロジェクトに `@solidjs/start` があれば `npm view @solidjs/start peerDependencies` で対応範囲を確かめ、Solid 1.x 専用なら start mode への移行を提案する。

新規作成には公式テンプレートを使う。

```bash
npx degit solidjs/templates/solid-v2/fullstack my-app   # SSR、サーバー関数、セッション込み
npx degit solidjs/templates/solid-v2/basic my-app       # クライアントのみ
```

## セットアップ

```ts
// vite.config.ts
import { defineConfig } from "vite";
import solid from "@solidjs/vite-plugin";
import { fileRoutes } from "filesystem-routing/vite";

export default defineConfig({
  plugins: [
    solid({
      ssr: true, // false にするとクライアント描画になり、サーバー関数は残る
      start: { middleware: "./src/middleware.ts", nodeServer: true },
      serverFunctions: { serverSetup: "./src/server-config.ts" },
      extensions: [".jsx", ".tsx"] // ファイルルートが出すモジュールもコンパイルする
    }),
    fileRoutes({ httpMethods: true, types: true })
  ]
});
```

- `index.html` もエントリファイルも書かない。`src/App.tsx` がアプリ、`src/Document.tsx` が HTML の外枠になる。
- `nodeServer: true` は `dist/server/node.js` を出力する。fetch 形式のランタイム（Workers、Deno、Bun）では `dist/server/server.js` の `{ fetch }` を使う。
- Vite 8 以降と Node.js 22.12 以降が必要。

## ルーティング

ルーターは JSX の外で一度だけ作る。`paths` はルート定義から型推論される URL ビルダー。

```ts
// src/router.ts
import { pageRoutes } from "virtual:file-routes";
import { createRouter, intentPreload } from "@solidjs/router";
import { fileRoutes } from "@solidjs/router/fs";

export const Router = createRouter({
  routes: fileRoutes(pageRoutes),
  preloadLinks: intentPreload() // リンクのプリロードは明示的に有効化する
});

export const { paths } = Router;
```

```tsx
// src/App.tsx
import { Loading } from "solid-js";
import { paths, Router } from "./router";

export default function App() {
  return (
    <Router>
      {props => (
        <>
          <nav><a href={paths()}>Home</a></nav>
          <Loading fallback={<p>Loading…</p>}>{props.children}</Loading>
        </>
      )}
    </Router>
  );
}
```

| ファイル | パス |
|---|---|
| `routes/index.tsx` | `/` |
| `routes/users.tsx` と `routes/users/` | `users.tsx` が `/users/*` のレイアウト（`props.children` を描画する） |
| `routes/users/[id].tsx` | `/users/:id` |
| `routes/blog/[[page]].tsx` | `/blog/:page?` |
| `routes/[...404].tsx` | キャッチオール |
| `routes/(auth)/login.tsx` | `/login`（グループ名は URL に出ない） |

- リンクは普通の `<a>` を使う。`<A>` コンポーネントはない。現在地の装飾は `[aria-current="page"]` と `[data-active]` で行う。
- セッションの状態は `useParams`、`useLocation`、`useNavigate`、`useSearchParams` で読む。

## データ取得

`query` で取得関数を包み、`preload` で先に開始し、コンポーネントでは Solid 本体のプリミティブで読む。
`createAsync` はない。

```tsx
// src/routes/users/[id].tsx
import { createMemo } from "solid-js";
import { query, type RouteDefinition, type RouteProps } from "@solidjs/router";
import { db } from "../../server/db";

const getUser = query(async (id: string) => {
  "use server";
  return db.users.find(id);
}, "user");

export const route = {
  preload: ({ params }) => void getUser(params.id!)
} satisfies RouteDefinition;

export default function User(props: RouteProps<"/users/:id">) {
  const user = createMemo(() => getUser(props.params.id));
  return <h1>{user().name}</h1>;
}
```

- `query` は、サーバーではリクエスト内の重複を排除し、ブラウザではプリロード結果を 5 秒間共有する。
- キー（第 2 引数）はアプリ全体で一意にする。個別の無効化には `getUser.keyFor(id)` を使う。
- 一覧は `createProjection(() => getUsers(), [], { key: "id" })` で読むと、行の DOM が保たれる。
- 継続的に更新される値には `liveQuery` を使う。ジェネレーターは、呼ばれるたびに現在の状態を最初に yield する。

## サーバー関数

`"use server"` を関数本体の先頭に置くと、本体はサーバーだけに残り、ブラウザからは HTTP 呼び出しになる。

**サーバー関数は公開エンドポイントとして扱う。** 型はコンパイル時の約束であり、実行時の入力は保証しない。
UI でボタンを隠しても、エンドポイントは誰でも呼べる。

```ts
import { db } from "./server/db";
import { getSession } from "./server/session";

export async function renameUser(id: string, name: string) {
  "use server";
  const session = await getSession();
  if (session?.userId !== id) throw new Error("Forbidden"); // 関数ごとに認可する
  if (typeof name !== "string" || name.length === 0 || name.length > 100) {
    throw new Error("Invalid name"); // 引数を実行時に検証する
  }
  await db.users.rename(id, name);
}
```

- **認可**は関数の中で行う。ミドルウェアだけに置くと、別経路の呼び出しで漏れる。
- **戻り値**には画面に必要なフィールドだけを含める。DB の行をそのまま返すと、すべてクライアントに届く。
- **CSRF**：POST の呼び出しは既定で同一オリジンに限られる。別オリジンを許すときは `configureServerFunctionsServer({ csrf: { origin: [...] } })` に列挙し、`csrf: false` にしない。
- **`GET(fn)`、`live`、`broadcast`** で宣言した関数は、既定ではオリジン検査を通らない。`query` で包んだサーバー関数も自動で GET になる。書き込み、課金、メール送信のような副作用や重い処理を入れない。
- 秘密を扱うモジュールでは `import "server-only"` を書く。クライアントから到達できるとビルドが失敗する。

## ミューテーションとフォーム

フォームには `formAction` を使う。JavaScript が読み込まれる前でも動く。
`redirect`、`reload`、`respond` は `@solidjs/web` から import する。

```tsx
import { formAction } from "@solidjs/router";
import { redirect } from "@solidjs/web";
import { db } from "./server/db";
import { requireUser } from "./server/session";

const createPost = formAction(async (form: FormData) => {
  "use server";
  const user = await requireUser();
  const title = String(form.get("title") ?? "").trim();
  if (!title) return { error: "タイトルを入力してください" };
  const post = await db.posts.create({ title, authorId: user.id });
  throw redirect(`/posts/${post.id}`);
});

export function PostForm() {
  return (
    <form action={createPost} method="post">
      <input name="title" required />
      <button type="submit">作成</button>
    </form>
  );
}
```

- `method="post"` は必須。固定の引数は `action={rename.with(id)}` で渡す。
- 想定内の失敗は値で返し、`useSubmissions(createPost).at(-1)?.result` で表示する。
- 送信中の表示は `form[aria-busy]` の CSS か、`.onSubmit(...)` の中で書く楽観的更新で行う。`useSubmission` と `useAction` に頼らない。
- フォーム以外では、イベントハンドラーからサーバー関数を直接呼ぶ。再検証とリダイレクトはルーターが適用する。
- POST のサーバー関数を呼ぶと、既定で画面上のすべての `query` が再検証される。範囲を絞るときは `respond(value, { revalidate: getUser.keyFor(id) })`、何も変えないときは `revalidate: ""` を返す。

ミューテーションの応答に再取得したデータを同梱し、往復を 1 回にするには、コレクターを登録する。

```ts
// src/server-config.ts
import { configureServerFunctionsServer } from "@solidjs/web/server-functions/server";
import { createFlightDataCollector } from "@solidjs/router/server";
import { Router } from "./router";

configureServerFunctionsServer({ collectFlightData: createFlightDataCollector(Router) });
```

コレクターは遷移先ルートの `preload` を再実行する。`preload` に書かれていない `query` は同梱されない。

## API ルートとミドルウェア

外部のクライアントや Webhook には API ルートを使う。自分の UI からはサーバー関数を呼ぶ。

```ts
// src/routes/api/users.ts
import type { APIHandler } from "filesystem-routing/api";
import { listUsers } from "../../server/db";

export const GET: APIHandler = async () => Response.json(await listUsers());
```

```ts
// src/middleware.ts
import type { StartMiddleware } from "@solidjs/vite-plugin";
import { createAPIHandler } from "filesystem-routing/api";
import routes from "virtual:file-routes";

const securityHeaders: StartMiddleware = async (event, next) => {
  const response = await next();
  response.headers.set("x-content-type-options", "nosniff");
  return response;
};

export default [securityHeaders, createAPIHandler(routes)] satisfies StartMiddleware[];
```

- `next()` に引数は渡さない。リクエストを差し替えるときは、先に `event.request` へ代入する。
- `event.nonce` と `event.renderMode` は `next()` より前に設定する。描画は `next()` の中で行われる。
- API ルートに CSRF 検査は付かない。Cookie で認証するなら、自分で `Origin` を検証する。

## SSR の注意点

- リクエストごとの状態は Provider の中で作る。モジュールスコープは全リクエストで共有される。
- リクエストには `getRequestEvent()`（`@solidjs/web`）でアクセスする。
- ハイドレーションはサーバーの取得結果を引き継ぐ。このとき計算関数は、解決しない偽の `Promise` と `fetch` で一度だけ実行される。計算の中で作った Promise や `import()` を、外側のキャッシュに保存しない。
- `Portal` はサーバーで例外を投げる。
- 時刻、乱数、`window` に依存する値はサーバーとクライアントで食い違う。`onSettled` で設定する。

## よくある落とし穴

| 症状 | 原因と対処 |
|---|---|
| サーバー専用コードがクライアントバンドルに入る | `"use server"` が先頭の文になっていない。先頭へ移し、依存モジュールに `import "server-only"` を加える |
| 別の画面のデータが返る | `query` のキーが重複している。一意にする |
| 遷移のたびにデータ取得が直列になる | `preload` で取得を開始していない |
| リダイレクト後のデータが別の往復で届く | コレクターが未登録、または `preload` に `query` がない |
| ホバーしてもプリロードされない | `preloadLinks` を渡していない |
| 検索の入力ごとに画面全体が再取得される | POST のサーバー関数がミューテーション扱いになっている。`query` で包む |
