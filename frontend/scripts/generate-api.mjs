import { createClient } from '@hey-api/openapi-ts'
import { mkdtemp, readdir, readFile, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'

const spec = fileURLToPath(new URL('../../docs/spec/openapi.bundle.yaml', import.meta.url))
const generated = fileURLToPath(new URL('../src/api/generated', import.meta.url))

function generate(output) {
  return createClient({
    input: spec,
    output,
    plugins: ['@hey-api/typescript', '@hey-api/client-fetch', '@hey-api/sdk'],
  })
}

async function filesIn(directory) {
  const entries = await readdir(directory, { withFileTypes: true })
  const names = await Promise.all(entries.map(async (entry) => {
    if (entry.isDirectory()) {
      return (await filesIn(join(directory, entry.name))).map((name) => join(entry.name, name))
    }
    return [entry.name]
  }))
  return names.flat().sort()
}

async function checkGenerated() {
  const temporary = await mkdtemp(join(tmpdir(), 'tasksnipper-openapi-'))
  try {
    await generate(temporary)
    const expected = await filesIn(temporary)
    const actual = await filesIn(generated).catch((error) => {
      if (error.code === 'ENOENT') return []
      throw error
    })
    const actualFiles = new Set(actual)
    const expectedFiles = new Set(expected)
    const differences = actual.filter((name) => !expectedFiles.has(name))
    for (const name of expected) {
      if (!actualFiles.has(name)
        || !(await readFile(join(temporary, name))).equals(await readFile(join(generated, name)))) {
        differences.push(name)
      }
    }
    if (differences.length) {
      console.error(`Generated API files differ. Run pnpm generate:api.\n${differences.sort().join('\n')}`)
      process.exitCode = 1
    } else {
      console.log('Generated API models and fetch SDK are up to date.')
    }
  } finally {
    await rm(temporary, { recursive: true, force: true })
  }
}

if (process.argv.includes('--check')) await checkGenerated()
else await generate(generated)
