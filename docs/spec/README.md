# API contracts

[OpenAPI](openapi.yaml) indexes the HTTP paths and schemas by feature. Edit the
files in `paths/` and `schemas/`. [AsyncAPI](asyncapi.yaml) describes the SSE payloads.

Install the contract tooling and run Redocly from this directory.

```sh
pnpm install --frozen-lockfile
pnpm lint
pnpm bundle
pnpm check
```

Redocly checks the OpenAPI structure, references, operation IDs, parameters,
tags, and security scheme references. Commit the regenerated
`openapi.bundle.yaml` alongside changes to its source. `pnpm check` checks lint
and bundle drift. The Python generator, TypeScript generator, and Schemathesis
use that bundle. See the [backend](../../backend/) and [frontend](../../frontend/)
for generator commands.
