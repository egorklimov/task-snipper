import { Copy, t } from '../../../i18n'
import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import type { FormEvent } from 'react'
import type { IngestionImport, IngestionImportCreate, IngestionProjectMapping, IngestionProvider, IngestionSourceOrganization, Organization, TaskSnipperApi } from '../../../api/client'
import { ErrorState, LoadingRows, PageNavigation, fieldControl, primaryButton, useIdempotentCreate } from '../../../shared/ui/ui'

import { ImportRoute } from './ImportRoute'
import { providerName } from './providerName'

export function ImportForm({ api, scope, organizations, onAccepted }: {
  api: TaskSnipperApi
  scope: string
  organizations: Organization[]
  onAccepted: (id: IngestionImport['importId']) => void
}) {
  const [provider, setProvider] = useState<IngestionProvider>('jira')
  const [tokens, setTokens] = useState<(string | undefined)[]>([undefined])
  const [source, setSource] = useState<IngestionSourceOrganization | null>(null)
  const [destination, setDestination] = useState<IngestionImportCreate['destination']['type']>('create')
  const [name, setName] = useState('')
  const [existingId, setExistingId] = useState<Organization['id'] | null>(null)
  const [mappings, setMappings] = useState<IngestionProjectMapping[]>([])
  const [mappingOpen, setMappingOpen] = useState(false)
  const page = tokens.length
  const token = tokens.at(-1)
  const sourceQuery = useQuery({
    queryKey: [scope, 'ingestion-sources', provider, token],
    queryFn: ({ signal }) => api.listIngestionSources(provider, 10, token, signal),
  })
  const mutation = useIdempotentCreate(api.startIngestion, ({ importId }) => onAccepted(importId))
  const existing = organizations.find((item) => item.id === existingId)
  const canStart = Boolean(source && (destination === 'create' || existing))

  function changePage(next: number) {
    if (next < page) setTokens(tokens.slice(0, -1))
    else if (sourceQuery.data?.nextPageToken) setTokens([...tokens, sourceQuery.data.nextPageToken])
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!source || mutation.isPending) return
    const input = { provider, organizationId: source.id }
    if (destination === 'create') {
      const title = name.trim()
      mutation.mutate({
        source: input,
        sourceOrganizationName: source.name,
        destination: { type: 'create', ...(title && title !== source.name && { name: title }) },
      })
    } else if (existing) {
      mutation.mutate({ source: input, sourceOrganizationName: source.name, destination: {
        type: 'existing', organizationId: existing.id,
        ...(mappings.length > 0 && { projectMappings: [...mappings].sort((a, b) => a.sourceProjectId.localeCompare(b.sourceProjectId)) }),
      } })
    }
  }

  return (
    <form className="grid gap-5" onSubmit={submit}>
      <ImportRoute provider={provider}
        source={<>
          <label className="grid gap-1.5 font-medium">{t(Copy.Ingestion.Provider)}<select className={fieldControl} value={provider} onChange={(event) => {
              setProvider(event.currentTarget.value === 'jira' ? 'jira' : 'youtrack')
              setTokens([undefined])
              setSource(null)
              setName('')
              setMappings([])
              setMappingOpen(false)
            }}>
              <option value="jira">{providerName('jira')}</option>
              <option value="youtrack">{providerName('youtrack')}</option>
            </select>
          </label>

          <fieldset className="min-w-0">
            <legend className="mb-2 font-medium">{t(Copy.Ingestion.SourceOrganization)}</legend>
            {source && !sourceQuery.data?.items.some(({ id }) => id === source.id) &&
              <p className="mb-2 text-sm text-muted wrap-anywhere">{t(Copy.Ingestion.Selected) + " "}{source.name}</p>}
            {sourceQuery.isError && <ErrorState error={sourceQuery.error} retry={() => void sourceQuery.refetch()} />}
            {sourceQuery.isPending && <LoadingRows count={2} />}
            {sourceQuery.data?.items.length === 0 && <p className="text-muted">{t(Copy.Ingestion.NoOrganizationsFound)}</p>}
            {Boolean(sourceQuery.data?.items.length) && <div className="overflow-hidden rounded-lg border border-line bg-surface">
              {sourceQuery.data?.items.map((item) => <label key={item.id}
                className="flex min-h-10 items-center gap-2 border-b border-line px-3 py-1.5 wrap-anywhere last:border-b-0 hover:bg-detail has-checked:bg-selected">
                <input type="radio" name="import-source" className="accent-accent" checked={source?.id === item.id} onChange={() => {
                  setSource(item)
                  setName(item.name)
                  setMappings([])
                }} />
                {item.name}
              </label>)}
              <PageNavigation label={t(Copy.Ingestion.SourcePages)} page={page} hasNext={Boolean(sourceQuery.data?.nextPageToken)} onPage={changePage} />
            </div>}
            {page > 1 && !sourceQuery.data?.items.length &&
              <PageNavigation label={t(Copy.Ingestion.SourcePages)} page={page} hasNext={Boolean(sourceQuery.data?.nextPageToken)} onPage={changePage} />}
          </fieldset>
        </>}
        destination={
          <fieldset className="grid min-w-0 gap-2">
            <legend className="sr-only">{t(Copy.Ingestion.Destination)}</legend>
            <div className="flex flex-wrap gap-x-4 gap-y-2">
              <label className="flex items-center gap-2">
                <input type="radio" name="import-target" className="accent-accent" checked={destination === 'create'} onChange={() => setDestination('create')} />{t(Copy.Ingestion.CreateOrganization)}</label>
              {organizations.length > 0 && <label className="flex items-center gap-2">
                <input type="radio" name="import-target" className="accent-accent" checked={destination === 'existing'} onChange={() => setDestination('existing')} />{t(Copy.Ingestion.UseExistingOrganization)}</label>}
            </div>
            {destination === 'create' ? <label className="grid gap-1.5 font-medium">{t(Copy.Ingestion.OrganizationName)}<input className={fieldControl} value={name} onChange={(event) => setName(event.currentTarget.value)} maxLength={200} placeholder={source?.name} />
            </label> : <label className="grid gap-1.5 font-medium">{t(Copy.Ingestion.TasksnipperOrganization)}<select className={fieldControl} value={existingId ?? ''} required onChange={(event) => {
                setExistingId(event.currentTarget.value ? Number(event.currentTarget.value) : null)
                setMappings([])
              }}>
                <option value="">{t(Copy.Ingestion.SelectAnOrganization)}</option>
                {organizations.map(({ id, title }) => <option key={id} value={id}>{title}</option>)}
              </select>
            </label>}
          </fieldset>
        } />
      {destination === 'existing' && existing && source && <details open={mappingOpen} className="rounded-lg border border-line px-3 py-2"
        onToggle={(event) => setMappingOpen(event.currentTarget.open)}>
        <summary className="min-h-8 cursor-pointer py-1 font-medium">{t(Copy.Ingestion.MapProjects)}{mappings.length > 0 && ' (' + mappings.length + ')'}</summary>
        {mappingOpen && <ProjectMappings key={JSON.stringify([provider, source.id, existing.id])}
          api={api} scope={scope} provider={provider} sourceId={source.id} organizationId={existing.id}
          mappings={mappings} onChange={setMappings} />}
      </details>}
      {mutation.isError && <ErrorState error={mutation.error} />}
      <div className="flex justify-end border-t border-line pt-4">
        <button type="submit" className={primaryButton} disabled={!canStart || mutation.isPending}>
          {mutation.isPending ? t(Copy.Ingestion.Starting) : t(Copy.Ingestion.StartImport)}
        </button>
      </div>
    </form>
  )
}

function ProjectMappings({ api, scope, provider, sourceId, organizationId, mappings, onChange }: {
  api: TaskSnipperApi
  scope: string
  provider: IngestionProvider
  sourceId: IngestionSourceOrganization['id']
  organizationId: Organization['id']
  mappings: IngestionProjectMapping[]
  onChange: (mappings: IngestionProjectMapping[]) => void
}) {
  const [tokens, setTokens] = useState<(string | undefined)[]>([undefined])
  const page = tokens.length
  const token = tokens.at(-1)
  const sources = useQuery({
    queryKey: [scope, 'ingestion-source-projects', provider, sourceId, token],
    queryFn: ({ signal }) => api.listIngestionProjects(provider, sourceId, 10, token, signal),
  })
  const destinations = useQuery({
    queryKey: [scope, 'projects', organizationId, 'catalog'],
    queryFn: ({ signal }) => api.listProjects(organizationId, signal),
  })

  function selectTarget(sourceProjectId: IngestionProjectMapping['sourceProjectId'], target: string) {
    const next = mappings.filter((item) => item.sourceProjectId !== sourceProjectId)
    if (target) next.push({ sourceProjectId, targetProjectId: Number(target) })
    onChange(next)
  }

  return (
    <div className="mt-2">
      {sources.isError && <ErrorState error={sources.error} retry={() => void sources.refetch()} />}
      {destinations.isError && <ErrorState error={destinations.error} retry={() => void destinations.refetch()} />}
      {(sources.isPending || destinations.isPending) && <LoadingRows count={2} />}
      {sources.data?.items.length === 0 && <p className="text-sm text-muted">{t(Copy.Ingestion.NoSourceProjects)}</p>}
      {destinations.data?.length === 0 && <p className="text-sm text-muted">{t(Copy.Ingestion.NoDestinationProjects)}</p>}
      {Boolean(destinations.data?.length) && <ul className="divide-y divide-line">
        {sources.data?.items.map((source) => {
          const selected = mappings.find(({ sourceProjectId }) => sourceProjectId === source.id)
          return <li key={source.id} className="grid items-center gap-1.5 py-2 sm:grid-cols-2 sm:gap-3">
            <label htmlFor={'mapping-' + source.id} className="text-sm font-medium wrap-anywhere">{source.name}</label>
            <select id={'mapping-' + source.id} className={fieldControl} value={selected?.targetProjectId ?? ''}
              onChange={(event) => selectTarget(source.id, event.currentTarget.value)}>
              <option value="">{t(Copy.Ingestion.Automatic)}</option>
              {destinations.data?.map(({ id, title }) => <option key={id} value={id}
                disabled={mappings.some((item) => item.sourceProjectId !== source.id && item.targetProjectId === id)}>{title}</option>)}
            </select>
          </li>
        })}
      </ul>}
      <PageNavigation label={t(Copy.Ingestion.SourceProjectPages)} page={page} hasNext={Boolean(sources.data?.nextPageToken)} onPage={(next) => {
        if (next < page) setTokens(tokens.slice(0, -1))
        else if (sources.data?.nextPageToken) setTokens([...tokens, sources.data.nextPageToken])
      }} />
    </div>
  )
}
