import { execFileSync } from 'node:child_process'
import { mkdtempSync, readFileSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'

const directory = mkdtempSync(join(tmpdir(), 'task-snipper-contract-'))
try {
  const bundle = join(directory, 'openapi.yaml')
  execFileSync(process.execPath, [
    'node_modules/@redocly/cli/bin/cli.js', 'bundle', 'task-snipper', '--output', bundle,
  ], { stdio: 'inherit' })
  if (!readFileSync(bundle).equals(readFileSync('openapi.bundle.yaml'))) {
    console.error('OpenAPI bundle is stale. Run pnpm bundle in docs/spec.')
    process.exitCode = 1
  }
} finally {
  rmSync(directory, { recursive: true, force: true })
}
