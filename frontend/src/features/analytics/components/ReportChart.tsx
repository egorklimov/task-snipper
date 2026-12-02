import { Copy, t } from '../../../i18n'
import type { Report } from '../../../api/client'

const formatNumber = new Intl.NumberFormat('en', { maximumFractionDigits: 1, notation: 'compact' }).format

export function ReportChart({ result }: { result: NonNullable<Report['result']> }) {
  const isProjectSummary = result.reportType === 'project_summary'
  const rows = isProjectSummary
    ? result.projects.map(({ projectId, title, issueCount, closedIssueCount }) => ({
      id: projectId, name: title, first: closedIssueCount, second: issueCount - closedIssueCount, total: issueCount,
    }))
    : result.employees.map(({ userId, name, issuesCreated, issuesCommentedOn, activityIndex }) => ({
      id: userId, name, first: issuesCreated, second: issuesCommentedOn, total: activityIndex,
    }))
  const rankedRows = rows.filter((row) => row.total > 0).sort((left, right) => right.total - left.total)
  const visibleRows = rankedRows.slice(0, 6)
  if (!visibleRows.length) return null

  const max = visibleRows[0].total
  const orderOfMagnitude = Math.max(1, 10 ** Math.floor(Math.log10(max / 4)))
  const tick = Math.ceil(max / (4 * orderOfMagnitude)) * orderOfMagnitude
  const scale = Math.ceil(max / tick) * tick
  const ticks = Array.from({ length: scale / tick + 1 }, (_, index) => index * tick)
  const rowGrid = 'grid grid-cols-[minmax(0,1fr)_3rem] items-center gap-x-2.5 sm:grid-cols-[minmax(0,9rem)_minmax(0,1fr)_3rem]'
  const title = isProjectSummary ? 'Tasks by project' : 'Activity by employee'
  const firstLabel = isProjectSummary ? 'Closed' : 'Created'
  const secondLabel = isProjectSummary ? 'Other statuses' : 'Commented on'
  const limited = rankedRows.length > visibleRows.length

  return (
    <figure className="m-0" aria-hidden="true">
      <figcaption className="mb-3 flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
        <span className="font-semibold">{title}</span>
        {limited && <span className="text-xs text-muted">{t(Copy.Analytics.Top) + " "}{visibleRows.length}</span>}
      </figcaption>
      <div className={rowGrid + ' mb-1.5 text-xs text-muted tabular-nums'}>
        <div className="flex justify-between sm:col-start-2">
          {ticks.map((value) => <span key={value}>{formatNumber(value)}</span>)}
        </div>
      </div>
      <ul className="grid gap-2.5">
        {visibleRows.map(({ id, name, first, second, total }) => (
          <li key={id} className={rowGrid + ' gap-y-1'}>
            <span className="col-span-2 text-sm wrap-anywhere sm:col-span-1">{name}</span>
            <div className="flex h-3 overflow-hidden rounded-sm bg-wash" title={firstLabel + ' ' + first + ' · ' + secondLabel + ' ' + second}>
              <span className="bg-accent" style={{ width: first / scale * 100 + '%' }} />
              <span className="bg-analytics-secondary" style={{
                width: second / scale * 100 + '%',
                ...(first > 0 && second > 0 && { boxShadow: 'inset 1px 0 var(--color-surface)' }),
              }} />
            </div>
            <span className="min-w-6 text-right text-sm font-medium tabular-nums">{formatNumber(total)}</span>
          </li>
        ))}
      </ul>
      <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted">
        <span className="inline-flex items-center gap-1.5"><span className="size-2 bg-accent" />{firstLabel}</span>
        <span className="inline-flex items-center gap-1.5"><span className="size-2 bg-analytics-secondary" />{secondLabel}</span>
      </div>
    </figure>
  )
}
