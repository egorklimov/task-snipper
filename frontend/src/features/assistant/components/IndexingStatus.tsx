import { Copy, t } from '../../../i18n'
import { useQuery } from '@tanstack/react-query'
import { CircleAlert, CircleCheck, CircleMinus, Clock3, Layers3 } from 'lucide-react'
import { ApiError } from '../../../api/client'
import type { IssueIndexStatus, Organization, TaskSnipperApi } from '../../../api/client'
import { ErrorState, LoadingRows, RefreshButton } from '../../../shared/ui/ui'

const states = {
  disabled: { label: 'Off', icon: CircleMinus, color: 'text-muted' },
  empty: { label: 'No tasks', icon: CircleMinus, color: 'text-muted' },
  indexing: { label: 'Indexing', icon: Clock3, color: 'text-accent' },
  needs_attention: { label: 'Needs attention', icon: CircleAlert, color: 'text-red-800' },
  ready: { label: 'Ready', icon: CircleCheck, color: 'text-success' },
} satisfies Record<IssueIndexStatus['state'], { label: string; icon: typeof Clock3; color: string }>

const countFormat = new Intl.NumberFormat('en')

export function IndexingStatus({ scope, organizationId, getStatus }: {
  scope: string
  organizationId: Organization['id']
  getStatus: NonNullable<TaskSnipperApi['getIssueIndexStatus']>
}) {
  const snapshot = useQuery({
    queryKey: [scope, 'issue-index-status', organizationId],
    queryFn: ({ signal }) => getStatus(organizationId, signal),
    refetchInterval: ({ state }) => {
      if (state.error || !state.data || state.data.state === 'disabled') return false
      return state.data.state === 'indexing' ? 5_000 : 30_000
    },
    refetchIntervalInBackground: false,
  })
  const errorStatus = snapshot.error instanceof ApiError ? snapshot.error.status : undefined
  if (errorStatus === 403) return null

  return (
    <section aria-label={t(Copy.Assistant.SearchIndexing)} className="panel mb-4 min-w-0 overflow-hidden rounded-xl border border-line">
      <header className="flex items-center justify-between gap-3 px-4 py-3.5 sm:px-5">
        <h2 className="flex min-w-0 items-center gap-2 text-base font-semibold tracking-tight">
          <Layers3 className="shrink-0 text-accent" size={17} aria-hidden />{" " + t(Copy.Assistant.SearchIndexing)}</h2>
        <RefreshButton label={t(Copy.Assistant.RefreshIndexingStatus)} refreshing={snapshot.isFetching} onClick={() => void snapshot.refetch()} />
      </header>
      {snapshot.isPending && <div className="px-4 pb-4 sm:px-5"><LoadingRows count={2} /></div>}
      {errorStatus === 503 ? <p className="px-4 pb-4 text-sm text-muted sm:px-5" role="status">{t(Copy.Assistant.SearchIndexingIsUnavailable)}</p>
        : snapshot.isError ? <div className="px-4 pb-2 sm:px-5"><ErrorState error={snapshot.error} retry={() => void snapshot.refetch()} /></div>
        : snapshot.data && <IndexCoverage data={snapshot.data} />}
    </section>
  )
}

function IndexCoverage({ data }: { data: IssueIndexStatus }) {
  const { indexedIssues, totalIssues, pendingIssues, failedIssues } = data
  const { label, icon: StateIcon, color } = states[data.state]
  const max = Math.max(totalIssues, 1)
  const percent = (count: number) => count / max * 100
  const counts = [
    { label: 'Indexed', count: indexedIssues, fill: 'bg-accent', marker: 'bg-accent' },
    { label: 'Pending', count: pendingIssues, fill: 'bg-accent/20', marker: 'border border-accent/40 bg-accent/15' },
    { label: 'Failed', count: failedIssues, fill: 'bg-red-600', marker: 'bg-red-600' },
  ]

  return (
    <>
      <div className="border-y border-line bg-detail/55 px-4 py-4 sm:px-5">
        <div className="mb-2 flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
          <p className="text-sm text-muted">
            <span className="font-semibold text-ink tabular-nums">{countFormat.format(indexedIssues)} / {countFormat.format(totalIssues)}</span>{" " + t(Copy.Assistant.Indexed)}</p>
          <p role="status" className={'flex items-center gap-1.5 text-sm font-medium ' + color}>
            <StateIcon size={15} aria-hidden /> {label}
          </p>
        </div>
        <div role="progressbar" aria-label={t(Copy.Assistant.IndexedTasks)} aria-valuenow={indexedIssues} aria-valuemax={max}
          aria-valuetext={countFormat.format(indexedIssues) + ' of ' + countFormat.format(totalIssues) + ' tasks indexed'}
          className="flex h-2.5 w-full overflow-hidden rounded-full bg-wash">
          {counts.map(({ label, count, fill }) => count > 0 && <span key={label} aria-hidden
            className={fill + ' transition-[width] motion-reduce:transition-none'} style={{ width: percent(count) + '%' }} />)}
        </div>
        <dl className="mt-3 grid grid-cols-3 gap-2">
          {counts.map(({ label, count, marker }) => <div key={label} className="min-w-0">
            <dt className="flex items-center gap-1.5 text-xs text-muted">
              <span className={'size-2 shrink-0 rounded-full ' + marker} aria-hidden /> {label}
            </dt>
            <dd className={'mt-0.5 font-semibold tabular-nums wrap-anywhere ' + (label === 'Failed' && count ? 'text-red-800' : '')}>
              {countFormat.format(count)}
            </dd>
          </div>)}
        </dl>
      </div>
      <dl className="flex flex-wrap items-baseline gap-x-2 gap-y-0.5 px-4 py-2.5 text-xs sm:px-5">
        <dt className="text-muted">{t(Copy.Assistant.Model)}</dt>
        <dd className="min-w-0 flex-1 font-medium wrap-anywhere">{data.model}</dd>
      </dl>
    </>
  )
}
