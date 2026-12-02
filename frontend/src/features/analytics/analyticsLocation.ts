import type { Organization, Report } from '../../api/client'

export type ReportView = Report['reportId'] | 'new' | null
export type AnalyticsLocation = { organizationId: Organization['id']; view: ReportView }

export function analyticsHref(organizationId: Organization['id'], view: ReportView = null) {
  const root = '#/organizations/' + organizationId + '/analytics'
  if (view === null) return root
  return root + '/reports/' + view
}

export function readAnalyticsLocation(hash: string): AnalyticsLocation | null {
  const canonical = hash.replace(/^#\/analytics\/([1-9]\d*)(?=\/|$)/, '#/organizations/$1/analytics')
  const match = /^#\/organizations\/([1-9]\d*)\/analytics(?:\/reports\/(new|[1-9]\d*))?$/.exec(canonical)
  if (!match) return null
  const organizationId = Number(match[1])
  const view = match[2] === 'new' ? 'new' : match[2] ? Number(match[2]) : null
  if (!Number.isSafeInteger(organizationId) || (typeof view === 'number' && !Number.isSafeInteger(view))) return null
  return { organizationId, view }
}
