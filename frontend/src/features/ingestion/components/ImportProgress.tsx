import { Copy, t } from '../../../i18n'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Check, Circle } from 'lucide-react'
import { useEffect, useState } from 'react'
import type { IngestionImport, IngestionProgress, Organization, TaskSnipperApi } from '../../../api/client'
import { importHref } from '../../../shared/routing/workspaceLocation'
import { ImportRoute } from './ImportRoute'
import { ErrorState, LoadingRows, RefreshButton, primaryButton } from '../../../shared/ui/ui'

const statuses: Record<IngestionImport['status'], string> = {
  queued: 'Queued', running: 'Running', succeeded: 'Complete', failed: 'Failed',
}

const phases: Record<IngestionImport['phase'], string> = {
  queued: 'Queued', organization: 'Organization', users: 'Users', projects: 'Projects', issues: 'Tasks', finished: 'Finished',
}

const steps = ['organization', 'users', 'projects', 'issues'] as const

const isPending = (result: Pick<IngestionImport, 'status'>) => result.status === 'queued' || result.status === 'running'

export function ImportProgress({ api, scope, id, onOpenOrganization }: {
  api: TaskSnipperApi
  scope: string
  id: IngestionImport['importId']
  onOpenOrganization: (id: Organization['id']) => Promise<void>
}) {
  const client = useQueryClient()
  const [connected, setConnected] = useState(false)
  const [live, setLive] = useState<IngestionProgress>()
  const key = [scope, 'ingestion-import', id]
  const query = useQuery({
    queryKey: key,
    queryFn: ({ signal }) => api.getIngestion(id, signal),
    refetchInterval: ({ state }) => !connected && state.data && isPending(state.data) ? 2_000 : false,
  })
  const terminal = Boolean(query.data && !isPending(query.data))
  const opening = useMutation({ mutationFn: onOpenOrganization })

  useEffect(() => {
    if (!api.subscribeToIngestion || terminal) return
    let active = true
    const queryKey = [scope, 'ingestion-import', id]
    function refresh() {
      void client.cancelQueries({ queryKey }).then(() => {
        if (active) return client.invalidateQueries({ queryKey })
      })
    }

    const unsubscribe = api.subscribeToIngestion(id, (message) => {
      if (!active) return
      if (message.type === 'disconnected') {
        setConnected(false)
      } else if (message.type === 'ready') {
        setConnected(true)
        refresh()
      } else {
        const next = message.progress
        setLive((previous) => previous && Date.parse(previous.occurredAt) > Date.parse(next.occurredAt) ? previous : next)
        if (!isPending(next)) refresh()
      }
    })
    return () => { active = false; unsubscribe() }
  }, [api, client, id, scope, terminal])

  const result = query.data
  const progress = live && (!result || (isPending(result) && Date.parse(live.occurredAt) >= Date.parse(result.updatedAt))) ? live : result
  if (!progress) {
    return query.isError
      ? <ErrorState error={query.error} retry={() => void query.refetch()} />
      : <LoadingRows count={2} />
  }
  const destination = result?.organizationId ?? (result?.destination.type === 'existing' ? result.destination.organizationId : undefined)
  const sourceName = result?.sourceOrganizationName ?? result?.source.organizationId
  const destinationName = result?.destinationOrganizationName
    ?? (result?.destination.type === 'create'
      ? result.destination.name ?? result.sourceOrganizationName ?? t(Copy.Ingestion.NewOrganization)
      : destination === undefined ? undefined : t(Copy.Ingestion.OrganizationNumber, { id: destination }))
  const activeStep = steps.findIndex((step) => step === progress.phase)

  return (
    <div className="grid gap-5">
      {result && <ImportRoute provider={result.source.provider}
        source={<p className="font-semibold wrap-anywhere">{sourceName}</p>}
        destination={<p className="font-semibold wrap-anywhere">{destinationName}</p>} />}
      <div className="flex items-center justify-between gap-2">
        <div role="status" className="flex flex-wrap items-baseline gap-2">
          <h2 className="text-xl font-[650] tracking-tight">{statuses[progress.status]}</h2>
          {progress.status === 'running' && progress.phase === 'queued' && <span className="text-muted">{phases.queued}</span>}
        </div>
        <RefreshButton label={t(Copy.Ingestion.RefreshImport)} refreshing={query.isFetching} onClick={() => void query.refetch()} />
      </div>
      {(progress.status !== 'failed' || progress.phase !== 'finished') && <ol aria-label={t(Copy.Ingestion.ImportPhases)} className="grid grid-cols-2 gap-1 border-y border-line py-2 sm:grid-cols-4">
        {steps.map((step, index) => {
          const current = step === progress.phase && progress.status === 'running'
          const complete = progress.status === 'succeeded' || index < activeStep
          return <li key={step} aria-current={current ? 'step' : undefined}
            className={'flex min-w-0 items-center gap-1.5 rounded-md px-2 py-2 text-sm ' + (current ? 'bg-selected font-semibold text-accent' : complete ? 'text-success' : 'text-muted')}>
            {complete ? <Check size={15} className="shrink-0" aria-hidden /> : <Circle size={12} className={current ? 'shrink-0 fill-current' : 'shrink-0'} aria-hidden />}
            {phases[step]}
            {complete && <span className="sr-only">{" " + t(Copy.Ingestion.Complete)}</span>}
          </li>
        })}
      </ol>}
      <dl className="grid grid-cols-3 gap-3 rounded-lg bg-detail p-3 tabular-nums">
        <div><dt className="text-muted">{t(Copy.Ingestion.Users)}</dt><dd className="font-semibold">{progress.counts.users}</dd></div>
        <div><dt className="text-muted">{t(Copy.Ingestion.Projects)}</dt><dd className="font-semibold">{progress.counts.projects}</dd></div>
        <div><dt className="text-muted">{t(Copy.Ingestion.Tasks)}</dt><dd className="font-semibold">{progress.counts.issues}</dd></div>
      </dl>
      {progress.phase === 'issues' && <div className="grid gap-1.5">
        <p role="status" className="text-sm text-muted tabular-nums">
          {progress.counts.issueProjectsCompleted} / {progress.counts.projects}{" " + t(Copy.Ingestion.ProjectsComplete)}</p>
        {progress.counts.projects > 0 && <progress aria-label={t(Copy.Ingestion.ProjectsProcessedForTasks)}
          className="h-2 w-full appearance-none overflow-hidden rounded-full bg-wash [&::-moz-progress-bar]:bg-accent [&::-webkit-progress-bar]:bg-wash [&::-webkit-progress-value]:rounded-full [&::-webkit-progress-value]:bg-accent"
          value={progress.counts.issueProjectsCompleted} max={progress.counts.projects} />}
      </div>}
      {query.isError && <ErrorState error={query.error} retry={() => void query.refetch()} />}
      {result?.status === 'failed' && <p role="alert" className="text-red-800">{result.failureReason || t(Copy.Ingestion.ImportFailed)}</p>}
      {opening.isError && <ErrorState error={opening.error} />}
      {terminal && <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line pt-4">
        <a href={importHref()} className="text-accent hover:underline">{t(Copy.Ingestion.NewImport)}</a>
        {result?.status === 'succeeded' && destination !== undefined &&
          <button type="button" className={primaryButton} disabled={opening.isPending} onClick={() => opening.mutate(destination)}>{t(Copy.Ingestion.OpenOrganization)}</button>}
      </div>}
    </div>
  )
}
