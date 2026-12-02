import { Copy, t } from '../../../i18n'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { ChartNoAxesColumnIncreasing, ChevronLeft, ChevronRight, Plus, UsersRound } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { analyticsHref } from '../analyticsLocation'
import type { ReportView } from '../analyticsLocation'
import { isPendingReport, reportListKey, reportTypeLabel } from '../analyticsReports'
import type { useAnalyticsReports } from '../analyticsReports'
import type { Organization, Project, Report, TaskSnipperApi } from '../../../api/client'
import { DateText, ErrorState, LoadingRows, PageNavigation, RefreshButton, secondaryButton } from '../../../shared/ui/ui'
import { ReportStatus } from './ReportStatus'
import { RequestReport } from './RequestReport'
import { ReportDetails } from './ReportDetails'

export function AnalyticsPanel({ api, scope, organization, projects, list, view, onRequested, onViewed }: {
  api: TaskSnipperApi
  scope: string
  organization: Organization
  projects: Project[]
  list: ReturnType<typeof useAnalyticsReports>['list']
  view: ReportView
  onRequested: (reportId: Report['reportId']) => void
  onViewed: (reportId: Report['reportId']) => void
}) {
  const organizationId = organization.id
  const client = useQueryClient()
  const [page, setPage] = useState(1)
  const reports = useQuery({
    queryKey: [...reportListKey(scope, organizationId), page],
    queryFn: ({ signal }) => api.listReportsPage(organizationId, { page, pageSize: 15 }, signal),
    refetchInterval: ({ state }) => state.data?.items.some(isPendingReport) ? 2_000 : false,
  })
  const rowToRestore = useRef<ReportView>(null)
  const listHeading = useRef<HTMLHeadingElement>(null)
  const detailHeading = useRef<HTMLHeadingElement>(null)
  const reportId = typeof view === 'number' ? view : null
  const data = reports.data
  const selectedSummary = data?.items.find((report) => report.reportId === reportId)
    ?? list.data?.find((report) => report.reportId === reportId)

  useEffect(() => {
    if (page > 1 && data?.items.length === 0 && !data.hasNext) setPage(page - 1)
  }, [data, page])

  useEffect(() => {
    if (view !== null) {
      detailHeading.current?.focus()
    } else if (rowToRestore.current !== null) {
      const previous = rowToRestore.current
      const target = document.getElementById('analytics-report-' + previous)
      const headingOrRow = target?.getClientRects().length ? target : listHeading.current
      headingOrRow?.focus()
    }
    rowToRestore.current = view
  }, [view])

  return (
    <div className="panel grid min-h-[29rem] items-stretch rounded-xl border border-line lg:grid-cols-[17rem_minmax(0,1fr)]">
      <aside aria-labelledby="analytics-reports-title"
        className={'min-w-0 rounded-xl bg-detail lg:rounded-r-none lg:border-r lg:border-line' + (view === null ? '' : ' hidden lg:block')}>
        <div className="flex flex-wrap items-center justify-between gap-x-2 gap-y-1 border-b border-line px-3 py-2.5">
          <h2 id="analytics-reports-title" ref={listHeading} tabIndex={-1} className="font-semibold">{t(Copy.Analytics.Reports)}</h2>
          <div className="flex items-center gap-1">
            <RefreshButton label={t(Copy.Analytics.RefreshReports)} refreshing={reports.isFetching} onClick={() => void reports.refetch()} />
            <a id="analytics-report-new" href={analyticsHref(organizationId, 'new')} aria-label={t(Copy.Analytics.NewReport)}
              aria-current={view === 'new' ? 'page' : undefined} className={secondaryButton + ' min-h-8 gap-1 px-2 text-accent aria-[current=page]:border-accent'}>
              <Plus size={14} aria-hidden />{" " + t(Copy.Analytics.New)}</a>
          </div>
        </div>
        <div className="p-2">
          {reports.isError && <ErrorState error={reports.error} retry={() => void reports.refetch()} />}
          {reports.isPending && <div className="px-2"><LoadingRows count={3} /></div>}
          {page === 1 && data?.items.length === 0 && <div className="px-3 py-5">
            <p className="font-medium">{t(Copy.Analytics.NoReportsYet)}</p>

          </div>}
          {Boolean(data?.items.length) && <ul className="grid gap-0.5">
            {data?.items.map((report) => {
              const Icon = report.reportType === 'project_summary' ? ChartNoAxesColumnIncreasing : UsersRound
              return (
                <li key={report.reportId}>
                  <a id={'analytics-report-' + report.reportId} href={analyticsHref(organizationId, report.reportId)}
                    aria-current={reportId === report.reportId ? 'page' : undefined}
                    className="grid min-h-14 grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-2.5 rounded-lg px-2.5 py-2.5 hover:bg-wash aria-[current=page]:bg-selected">
                    <Icon size={17} className="text-accent" aria-hidden />
                    <span className="min-w-0">
                      <span className="block font-semibold">{reportTypeLabel[report.reportType]} <span className="sr-only">#{report.reportId}</span></span>
                      <span className="mt-0.5 flex flex-wrap items-center gap-x-2 text-xs text-muted">
                        <ReportStatus status={report.status} />
                        <DateText iso={report.createdAt} />
                        <span aria-hidden className="tabular-nums">#{report.reportId}</span>
                      </span>
                    </span>
                    <ChevronRight size={14} className="text-muted lg:hidden" aria-hidden />
                  </a>
                </li>
              )
            })}
          </ul>}
          <PageNavigation label={t(Copy.Analytics.ReportPages)} page={page} hasNext={data?.hasNext ?? false} onPage={setPage} />
        </div>
      </aside>

      {view === null ? (
        <div className="hidden items-center justify-center px-6 text-center lg:flex">
          {Boolean(list.data?.length) && <p className="text-sm text-muted">{t(Copy.Analytics.SelectAReport)}</p>}
        </div>
      ) : (
        <section aria-label={view === 'new' ? t(Copy.Analytics.RequestReport) : t(Copy.Analytics.ReportDetails)} className="min-w-0">
          <div className="flex min-h-[3.65rem] items-center border-b border-line px-3 sm:px-5">
            <a href={analyticsHref(organizationId)} className="inline-flex min-h-9 items-center gap-1 rounded-md px-2 text-sm font-medium text-accent hover:bg-wash">
              <ChevronLeft size={16} aria-hidden />{" " + t(Copy.Analytics.AllReports)}</a>
          </div>
          <div className="px-4 pt-5 pb-7 sm:px-7 sm:pt-6 sm:pb-8">
            {view === 'new' ? <>
              <h2 ref={detailHeading} tabIndex={-1} className="mb-5 text-2xl font-[650] tracking-tight">{t(Copy.Analytics.RequestReport)}</h2>
              <RequestReport api={api} organizationId={organizationId} projects={projects} onRequested={(id) => {
                setPage(1)
                onRequested(id)
                const queryKey = reportListKey(scope, organizationId)
                void client.cancelQueries({ queryKey }).then(() => client.invalidateQueries({ queryKey }))
              }} />
            </> : <ReportDetails key={view} api={api} scope={scope} organizationId={organizationId} reportId={view}
              summary={selectedSummary} headingRef={detailHeading} projects={projects} onViewed={onViewed} />}
          </div>
        </section>
      )}
    </div>
  )
}
