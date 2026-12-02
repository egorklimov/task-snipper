# TaskSnipper UI

A local issue tracker built with React, TypeScript, and Tailwind CSS. Requires Node.js 22.18+ and pnpm 11.25.0.

## Run locally

```sh
pnpm install --frozen-lockfile
pnpm dev
```

Open the address printed by Vite. **Mock data** is the default. The browser stores demo data locally.

## Connect to FastAPI

In **Connection settings**, select **REST API** and enter the base URL, including the `/v1` prefix. Sign in with email and password or accept an organization invitation. FastAPI manages the session cookie.

To set startup defaults, copy `.env.example` to `.env.local`:

- `VITE_TASKSNIPPER_MODE=api` starts in REST API mode.
- `VITE_TASKSNIPPER_API_BASE_URL=/v1` uses the Vite proxy. For a direct connection, enter a full URL such as `http://127.0.0.1:8000/v1`. For cookie authentication use the same-origin proxy. A direct connection requires credentialed CORS and compatible cookie settings.
- `TASKSNIPPER_PROXY_TARGET=http://127.0.0.1:8000` sets the FastAPI address used by the proxy.

Start the [local stack](../README.md#run-locally) or run `uv run tasksnipper-api` from [backend](../backend/) after setting up its database. The backend provides paginated lists of organizations, projects, and tasks. Consult the backend README for implementation coverage. The UI displays API errors and offers retries for reads.

Creating a task or posting a comment returns the saved item with `201 Created` in REST API mode. The UI refreshes the relevant list after the write succeeds. The server assigns the initial status, and the accepted status values depend on the project.

## Manage data

On an empty server, create an organization, then add a project or use **Manage users** to create an account. **Manage workspace** opens organization details, project settings, and user lookup. Open **Analytics** from the workspace navigation to run a report. Open a task to edit it, link it to another task, change its status, or manage comments.

## Live issue updates

REST API mode subscribes to the selected organization using the SSE contract in `../docs/spec/asyncapi.yaml`. The UI reads current issue data over REST on `ready`, including after reconnecting. Issue creation, update, and deletion events refresh the affected project list and task details. The **Analytics** tab listens for report readiness and refreshes reports from REST, including after reconnecting.

## OpenAPI generation and build

```sh
pnpm generate:api
pnpm check:api
pnpm build
```

Rebuild the [OpenAPI bundle](../docs/spec/README.md) before running `pnpm generate:api`. It generates TypeScript models, operation functions, and the Fetch client in `src/api/generated/`. Use `pnpm check:api` to compare those files with a fresh generation.

`src/api/client.ts` configures the generated SDK and adapts its results for the UI and mock mode. The adapter handles connection settings, pagination, and error messages.

## Frontend structure

- `src/app` connects the session, routing, and workspace shell.
- `src/features/<feature>` owns its screens, forms, and feature-specific queries.
- `src/shared` holds reusable UI and route helpers. Theme tokens live in `src/styles.css`.
- `src/api` adapts the generated SDK and the in-browser demo data.
- `src/i18n/en.ts` holds interface phrases. Use `t(Copy.Section.Phrase)` and run `pnpm generate:i18n` after adding keys. `pnpm typecheck` checks key drift and placeholder types.

## Checks

```sh
pnpm lint
pnpm knip
pnpm exec playwright install chromium
pnpm test:e2e
```

Playwright starts Vite in mock mode for the desktop and mobile scenarios.
Set `PLAYWRIGHT_REST_URL=http://127.0.0.1:8080` with the [seeded Compose
stack](../README.md#run-locally) to include the FastAPI sign-in scenario.
`PLAYWRIGHT_REST_EMAIL` and `PLAYWRIGHT_REST_PASSWORD` override the demo credentials.
