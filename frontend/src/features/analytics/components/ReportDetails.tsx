import { Copy, t } from '../../../i18n'
import { useQuery } from '@tanstack/react-query'
import { useEffect } from 'react'
import type { RefObject } from 'react'
import { isPendingReport, reportTypeLabel } from '../analyticsReports'
import type { Organization, Project, Report, ReportSummary, TaskSnipperApi } from '../../../api/client'
import { ReportChart } from './ReportChart'
import { DateText, ErrorState, LoadingRows, RefreshButton } from '../../../shared/ui/ui'
import { ReportStatus } from './ReportStatus'
import { allTimeStart } from './RequestReport'

export function ReportDetails({ api, scope, organizationId, reportId, summary, headingRef, projects, onViewed }: {
  api: TaskSnipperApi
  scope: string
  organizationId: Organization['id']
  reportId: Report['reportId']
  summary?: ReportSummary
  headingRef: RefObject<HTMLHeadingElement | null>
  projects: Project[]
  onViewed: (reportId: Report['reportId']) => void
}) {
  const query = useQuery({
    queryKey: [scope, 'report', organizationId, reportId],
    queryFn: ({ signal }) => api.getReport(organizationId, reportId, signal),
    refetchInterval: (query) => query.state.data && isPendingReport(query.state.data) ? 2_000 : false,
  })
  const report = query.data
  const ready = !query.isError && report?.status === 'succeeded' && Boolean(report.result)
  const reportType = report?.reportType ?? summary?.reportType
  useEffect(() => {
    if (ready) onViewed(reportId)
  }, [onViewed, ready, reportId])

  return (
    <>
      <header className="mb-5 flex items-start justify-between gap-2">
        <div className="min-w-0">
          <h2 ref={headingRef} tabIndex={-1} className="text-2xl leading-tight font-[650] tracking-tight sm:text-[1.75rem]">
            {reportType ? reportTypeLabel[reportType] : t(Copy.Analytics.ReportNumber, { id: reportId })}
          </h2>
          <div className="mt-1.5 flex items-center gap-3 text-sm text-muted tabular-nums">
            {reportType && <span>{t(Copy.Analytics.Report)}{reportId}</span>}
            {report && <ReportStatus status={report.status} live />}
          </div>
        </div>
        <RefreshButton label={t(Copy.Analytics.RefreshReport)} refreshing={query.isFetching} onClick={() => void query.refetch()} />
      </header>
      {query.isPending ? <LoadingRows count={3} /> : query.isError
        ? <ErrorState error={query.error} retry={() => void query.refetch()} />
        : <div className="grid gap-6">
          <dl className="grid grid-cols-2 gap-x-3 gap-y-3 rounded-lg bg-detail px-3 py-3 text-sm wrap-anywhere sm:px-4 xl:grid-cols-4">
            {Date.parse(query.data.filters.createdFrom) === Date.parse(allTimeStart)
              ? <div><dt className="text-xs text-muted">{t(Copy.Analytics.Period)}</dt><dd className="mt-0.5">{t(Copy.Analytics.AllTime)}</dd></div>
              : <div><dt className="text-xs text-muted">{t(Copy.Analytics.From)}</dt><dd className="mt-0.5"><DateText iso={query.data.filters.createdFrom} full /></dd></div>}
            <div><dt className="text-xs text-muted">{t(Copy.Analytics.To)}</dt><dd className="mt-0.5"><DateText iso={query.data.filters.createdBefore} full /></dd></div>
            {query.data.reportType === 'project_summary' && <div>
              <dt className="text-xs text-muted">{t(Copy.Analytics.Projects)}</dt>
              <dd className="mt-0.5">{query.data.filters.projectIds?.map((id) => projects.find((item) => item.id === id)?.title ?? 'Project #' + id).join(', ') ?? 'All projects'}</dd>
            </div>}
            {query.data.result && <div>
              <dt className="text-xs text-muted">{t(Copy.Analytics.GeneratedAt)}</dt>
              <dd className="mt-0.5"><DateText iso={query.data.result.asOf} full /></dd>
            </div>}
          </dl>
          {query.data.result && <>
            <ReportChart result={query.data.result} />
            <ReportResult result={query.data.result} />
          </>}
          {isPendingReport(query.data) && <p className="text-muted">{t(Copy.Analytics.WaitingForResults)}</p>}
          {query.data.status === 'failed' && <p role="alert" className="text-red-800">{query.data.failureReason || 'The report could not be generated.'}</p>}
        </div>}
    </>
  )
}

const cell = 'border-b border-line py-2.5 align-top'

const metric = cell + ' pl-4 text-right tabular-nums'

const tableHead = 'bg-detail text-xs text-muted'

function ReportResult({ result }: { result: NonNullable<Report['result']> }) {
  if (result.reportType === 'project_summary') {
    return (
      <div>
        <h3 className="mb-2 font-semibold">{t(Copy.Analytics.ProjectTotals)}</h3>
        <div className="overflow-x-auto rounded-lg border border-line">
          <table className="w-full text-sm">
            <caption className="sr-only">{t(Copy.Analytics.ProjectTotals)}</caption>
            <thead className={tableHead}><tr>
              <th scope="col" className={cell + ' pl-3 text-left'}>{t(Copy.Analytics.Project)}</th>
              <th scope="col" className={metric}>{t(Copy.Analytics.Created)}</th>
              <th scope="col" className={metric + ' pr-3'}>{t(Copy.Analytics.Closed)}</th>
            </tr></thead>
            <tbody>
              {result.projects.map((row) => <tr key={row.projectId}>
                <th scope="row" className={cell + ' pl-3 text-left font-medium wrap-anywhere'}>{row.title}</th>
                <td className={metric}>{row.issueCount}</td>
                <td className={metric + ' pr-3'}>{row.closedIssueCount}</td>
              </tr>)}
            </tbody>
            <tfoot className="font-semibold"><tr>
              <th scope="row" className="py-2.5 pl-3 text-left">{t(Copy.Analytics.Total)}</th>
              <td className="py-2.5 pl-4 text-right tabular-nums">{result.issueCount}</td>
              <td className="py-2.5 pr-3 pl-4 text-right tabular-nums">{result.closedIssueCount}</td>
            </tr></tfoot>
          </table>
        </div>
        {!result.projects.length && <p className="mt-2 px-2 text-sm text-muted">{t(Copy.Analytics.NoProjectsInThisReport)}</p>}
      </div>
    )
  }

  if (!result.employees.length) return <p className="text-muted">{t(Copy.Analytics.NoEmployeeActivityInThisPeriod)}</p>
  return (
    <div>
      <h3 className="mb-2 font-semibold">{t(Copy.Analytics.EmployeeTotals)}</h3>
      <div className="overflow-x-auto rounded-lg border border-line">
        <table className="w-full text-sm">
          <caption className="sr-only">{t(Copy.Analytics.EmployeeActivity)}</caption>
          <thead className={tableHead}><tr>
            <th scope="col" className={cell + ' pl-3 text-left'}>{t(Copy.Analytics.Employee)}</th>
            <th scope="col" className={metric}>{t(Copy.Analytics.IssuesCreated)}</th>
            <th scope="col" className={metric}>{t(Copy.Analytics.IssuesCommentedOn)}</th>
            <th scope="col" className={metric + ' pr-3'}>{t(Copy.Analytics.ActivityIndex)}</th>
          </tr></thead>
          <tbody>
            {result.employees.map((row) => <tr key={row.userId} className="last:[&>*]:border-b-0">
              <th scope="row" className={cell + ' pl-3 text-left font-medium wrap-anywhere'}>{row.name}</th>
              <td className={metric}>{row.issuesCreated}</td>
              <td className={metric}>{row.issuesCommentedOn}</td>
              <td className={metric + ' pr-3 font-semibold text-ink'}>{row.activityIndex}</td>
            </tr>)}
          </tbody>
        </table>
      </div>
    </div>
  )
}
