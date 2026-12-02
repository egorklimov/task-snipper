import { Copy, t } from '../../../i18n'
import { useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { analyticsHref } from '../analyticsLocation'
import { reportTypeLabel } from '../analyticsReports'
import type { Organization, Project, Report, ReportFilters, TaskSnipperApi } from '../../../api/client'
import { ErrorState, fieldControl, primaryButton, secondaryButton, useIdempotentCreate } from '../../../shared/ui/ui'

export const allTimeStart = '0001-01-01T00:00:00.000Z'

const radioLabel = 'inline-flex min-h-9 items-center gap-2 rounded-md px-2.5 hover:bg-wash has-checked:bg-selected'

export function RequestReport({ api, organizationId, projects, onRequested }: {
  api: TaskSnipperApi
  organizationId: Organization['id']
  projects: Project[]
  onRequested: (reportId: Report['reportId']) => void
}) {
  const [reportType, setReportType] = useState<Report['reportType']>('project_summary')
  const [customPeriod, setCustomPeriod] = useState(false)
  const [from, setFrom] = useState('')
  const [before, setBefore] = useState('')
  const [selectProjects, setSelectProjects] = useState(false)
  const [projectIds, setProjectIds] = useState<Project['id'][]>([])
  const [invalidRange, setInvalidRange] = useState(false)
  const allTimeBefore = useRef<string | null>(null)
  const useProjectFilter = reportType === 'project_summary' && selectProjects && projects.length > 0
  const chosenProjects = projectIds.filter((id) => projects.some((project) => project.id === id))
  const canSubmit = (!customPeriod || (Boolean(from) && Boolean(before))) && (!useProjectFilter || chosenProjects.length > 0)
  const mutation = useIdempotentCreate(
    (filters: ReportFilters, key) => api.createReport(organizationId, filters, key),
    ({ reportId }) => onRequested(reportId),
  )

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!canSubmit || mutation.isPending) return

    let createdFrom = allTimeStart
    let createdBefore: string
    if (customPeriod) {
      const start = new Date(from)
      const end = new Date(before)
      if (!(start.getTime() < end.getTime())) {
        setInvalidRange(true)
        return
      }
      createdFrom = start.toISOString()
      createdBefore = end.toISOString()
    } else {
      // Keep the exclusive cutoff stable if the same submission needs to be retried.
      allTimeBefore.current ??= new Date().toISOString()
      createdBefore = allTimeBefore.current
    }

    mutation.mutate({
      reportType, createdFrom, createdBefore,
      ...(useProjectFilter && { projectIds: chosenProjects.sort((left, right) => left - right) }),
    })
  }

  return (
    <form className="grid max-w-xl gap-4" onSubmit={submit}>
      <label className="grid gap-1.5 font-medium">{t(Copy.Analytics.ReportType)}<select className={fieldControl} value={reportType}
          onChange={(event) => setReportType(event.currentTarget.value === 'employee_activity' ? 'employee_activity' : 'project_summary')}>
          <option value="project_summary">{reportTypeLabel.project_summary}</option>
          <option value="employee_activity">{reportTypeLabel.employee_activity}</option>
        </select>
      </label>
      <fieldset className="min-w-0">
        <legend className="mb-1.5 font-medium">{t(Copy.Analytics.Period)}</legend>
        <div className="flex flex-wrap gap-1">
          <label className={radioLabel}>
            <input type="radio" name="report-period" className="accent-accent" checked={!customPeriod} onChange={() => setCustomPeriod(false)} />{t(Copy.Analytics.AllTime)}</label>
          <label className={radioLabel}>
            <input type="radio" name="report-period" className="accent-accent" checked={customPeriod} onChange={() => setCustomPeriod(true)} />{t(Copy.Analytics.CustomRange)}</label>
        </div>
        {customPeriod && <>
          <div className="mt-2 grid gap-3 sm:grid-cols-2">
            <label className="grid min-w-0 gap-1.5 font-medium">{t(Copy.Analytics.From)}<input type="datetime-local" className={fieldControl} value={from} required aria-invalid={invalidRange || undefined}
                onChange={(event) => { setFrom(event.currentTarget.value); setInvalidRange(false) }} />
            </label>
            <label className="grid min-w-0 gap-1.5 font-medium">{t(Copy.Analytics.To)}<input type="datetime-local" className={fieldControl} value={before} required aria-invalid={invalidRange || undefined}
                onChange={(event) => { setBefore(event.currentTarget.value); setInvalidRange(false) }} />
            </label>
          </div>
          {invalidRange && <p role="alert" className="mt-2 text-red-800">{t(Copy.Analytics.ChooseALaterEndDate)}</p>}
        </>}
      </fieldset>
      {reportType === 'project_summary' && <fieldset className="min-w-0">
        <legend className="mb-1.5 font-medium">{t(Copy.Analytics.Projects)}</legend>
        <div className="flex flex-wrap gap-1">
          <label className={radioLabel}>
            <input type="radio" name="report-projects" className="accent-accent" checked={!useProjectFilter} onChange={() => setSelectProjects(false)} />{t(Copy.Analytics.AllProjects)}</label>
          {projects.length > 0 && <label className={radioLabel}>
            <input type="radio" name="report-projects" className="accent-accent" checked={useProjectFilter} onChange={() => setSelectProjects(true)} />{t(Copy.Analytics.SelectedProjects)}</label>}
        </div>
        {useProjectFilter && <div className="mt-2 grid max-h-40 overflow-auto rounded-lg border border-line bg-surface">
          {projects.map(({ id, title }) => <label key={id} className="flex min-h-9 items-center gap-2 border-b border-line px-3 py-1.5 wrap-anywhere last:border-b-0 hover:bg-detail">
            <input type="checkbox" className="accent-accent" checked={projectIds.includes(id)}
              onChange={() => setProjectIds((selected) => selected.includes(id) ? selected.filter((item) => item !== id) : [...selected, id])} />
            {title}
          </label>)}
        </div>}
      </fieldset>}
      {mutation.isError && <ErrorState error={mutation.error} />}
      <div className="mt-1 flex justify-end gap-2 border-t border-line pt-4">
        <a href={analyticsHref(organizationId)} className={secondaryButton}>{t(Copy.Analytics.Cancel)}</a>
        <button type="submit" className={primaryButton} disabled={mutation.isPending || !canSubmit}>
          {mutation.isPending ? t(Copy.Analytics.Requesting) : t(Copy.Analytics.RequestReport)}
        </button>
      </div>
    </form>
  )
}
