import { Copy, t } from '../i18n'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { fieldControl, primaryButton } from '../shared/ui/ui'
import type { Connection } from './connection'

export function ConnectionSettings({ connection, onSave }: { connection: Connection; onSave: (value: Connection) => void }) {
  const [mode, setMode] = useState(connection.mode)
  const [baseUrl, setBaseUrl] = useState(connection.baseUrl)
  const [error, setError] = useState('')

  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const address = baseUrl.trim().replace(/\/+$/, '')
    if (mode === 'api') {
      try {
        const url = new URL(address, window.location.origin)
        const isRelative = address.startsWith('/') && !address.startsWith('//') && !address.includes('\\')
        if ((!isRelative && !/^https?:\/\//i.test(address)) || !address || url.search || url.hash || url.username || url.password) {
          throw new Error('Invalid base URL')
        }
      } catch {
        setError('Enter /v1 or a full HTTP(S) URL.')
        return
      }
    }
    onSave({ mode, baseUrl: mode === 'api' ? address : connection.baseUrl })
  }

  return (
    <form onSubmit={save} className="grid gap-4">
      <fieldset className="grid gap-2">
        <legend className="mb-2 font-semibold">{t(Copy.Workspace.DataSource)}</legend>
        <label className="flex items-center gap-2"><input type="radio" name="mode" value="mock" className="accent-accent"
          checked={mode === 'mock'} onChange={() => setMode('mock')} />{" " + t(Copy.Workspace.DemoData)}</label>
        <label className="flex items-center gap-2"><input type="radio" name="mode" value="api" className="accent-accent"
          checked={mode === 'api'} onChange={() => setMode('api')} />{" " + t(Copy.Workspace.RestApi)}</label>
      </fieldset>
      {mode === 'api' && <>
        <label className="grid gap-1.5 font-medium">{t(Copy.Workspace.ApiBaseUrl)}<input value={baseUrl} placeholder="/v1" className={fieldControl} aria-invalid={Boolean(error)}
            aria-describedby={error ? 'base-url-error' : undefined}
            onChange={(event) => { setBaseUrl(event.currentTarget.value); setError('') }} required />
        </label>
        {error && <p id="base-url-error" role="alert" className="text-red-800">{error}</p>}
      </>}
      <button type="submit" className={primaryButton + ' justify-self-end'}>{t(Copy.Workspace.Apply)}</button>
    </form>
  )
}
