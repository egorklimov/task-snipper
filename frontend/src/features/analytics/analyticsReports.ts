import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useMemo, useState } from 'react'
import type { Organization, Report, ReportSummary, TaskSnipperApi } from '../../api/client'

type ReportId = Report['reportId']

export const reportTypeLabel: Record<Report['reportType'], string> = {
  project_summary: 'Project summary',
  employee_activity: 'Employee activity',
}

export const isPendingReport = ({ status }: ReportSummary) => status === 'queued' || status === 'running'

export function reportListKey(scope: string, organizationId: Organization['id'] | undefined) {
  return [scope, 'reports', organizationId]
}

function readViewed(key: string): ReportId[] {
  try {
    const ids: unknown = JSON.parse(localStorage.getItem(key) ?? '[]')
    return Array.isArray(ids) ? ids.filter((id): id is ReportId => Number.isSafeInteger(id) && id > 0) : []
  } catch {
    return []
  }
}

export function useAnalyticsReports(
  api: TaskSnipperApi,
  scope: string,
  organizationId: Organization['id'] | undefined,
  source: string,
  openReportId: ReportId | null,
) {
  const client = useQueryClient()
  const storageKey = organizationId === undefined
    ? undefined
    : 'tasksnipper.analytics.viewed.' + JSON.stringify([source, organizationId])
  const viewed = useMemo(() => storageKey ? new Set(readViewed(storageKey)) : new Set<ReportId>(), [storageKey])
  const [mutedByOrganization, setMutedByOrganization] = useState<Record<string, ReadonlySet<ReportId>>>({})
  const list = useQuery({
    queryKey: reportListKey(scope, organizationId),
    queryFn: ({ signal }) => organizationId === undefined ? Promise.resolve([]) : api.listReports(organizationId, signal),
    enabled: organizationId !== undefined,
    refetchInterval: (query) => query.state.data?.some(isPendingReport) ? 2_000 : false,
  })

  useEffect(() => {
    if (organizationId === undefined || !api.subscribeToReportUpdates) return
    let active = true
    const unsubscribe = api.subscribeToReportUpdates(organizationId, (reportId) => {
      const details = [scope, 'report', organizationId]
      const keys = [reportListKey(scope, organizationId), reportId === undefined ? details : [...details, reportId]]
      for (const queryKey of keys) {
        // Restart reads that may have started before the ready event.
        void client.cancelQueries({ queryKey }).then(() => {
          if (active) return client.invalidateQueries({ queryKey })
        })
      }
    })
    return () => { active = false; unsubscribe() }
  }, [api, client, organizationId, scope])

  const dismiss = useCallback((reportId: ReportId) => {
    if (!storageKey) return
    setMutedByOrganization((current) => {
      if (current[storageKey]?.has(reportId)) return current
      return { ...current, [storageKey]: new Set([...(current[storageKey] ?? []), reportId]) }
    })
  }, [storageKey])

  const markViewed = useCallback((reportId: ReportId) => {
    if (!storageKey) return
    dismiss(reportId)
    try {
      const ids = readViewed(storageKey)
      if (!ids.includes(reportId)) localStorage.setItem(storageKey, JSON.stringify([...ids, reportId]))
    } catch {
      // The in-memory dismissal still applies when browser storage is unavailable.
    }
  }, [dismiss, storageKey])

  const muted = storageKey === undefined ? undefined : mutedByOrganization[storageKey]
  const notification = list.data?.find(({ reportId, status }) =>
    status === 'succeeded' && reportId !== openReportId && !viewed.has(reportId) && !muted?.has(reportId))

  return { list, notification, dismiss, markViewed }
}
