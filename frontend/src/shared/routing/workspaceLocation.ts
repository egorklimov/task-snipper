import type { AssistantSession, IngestionImport, Issue, Organization, Project } from '../../api/client'

export const organizationsHref = '#/organizations'

function organizationHref(organizationId: Organization['id']) {
  return organizationsHref + '/' + organizationId
}

function positiveId(raw: string | null | undefined) {
  if (!raw || !/^[1-9]\d*$/.test(raw)) return undefined
  const value = Number(raw)
  return Number.isSafeInteger(value) ? value : undefined
}

export function projectHref(organizationId: Organization['id'], projectId?: Project['id']) {
  return organizationHref(organizationId) + '/projects' + (projectId === undefined ? '' : '/' + projectId)
}

export function issueHref(organizationId: Organization['id'], projectId: Project['id'], shortId: Issue['shortId']) {
  return projectHref(organizationId, projectId) + '/issues/' + encodeURIComponent(shortId)
}

export function readProjectLocation(hash: string) {
  const canonical = hash.replace(/^#\/projects\/([1-9]\d*)(?=\/|$)/, '#/organizations/$1/projects')
  const match = /^#\/organizations\/([1-9]\d*)\/projects(?:\/([1-9]\d*)(?:\/issues\/([^/]*))?)?$/.exec(canonical)
  if (!match) return null
  const organizationId = positiveId(match[1])
  const projectId = positiveId(match[2])
  if (organizationId === undefined || (match[2] && projectId === undefined)) return null
  try {
    const issueShortId = match[3] === undefined ? undefined : decodeURIComponent(match[3])
    return { organizationId, projectId, issueShortId }
  } catch {
    return null
  }
}

export type WorkspaceSettingsSection = 'organization' | 'project' | 'users'

export function settingsHref(organizationId: Organization['id'], section: WorkspaceSettingsSection, projectId?: Project['id']) {
  return organizationHref(organizationId) + '/settings/' + section + projectContext(projectId)
}

export function readSettingsLocation(hash: string) {
  const [path, query] = hash.split('?')
  const match = /^#\/organizations\/([1-9]\d*)\/settings\/(organization|project|users)$/.exec(path)
  if (!match) return null
  const organizationId = positiveId(match[1])
  if (organizationId === undefined) return null
  return { organizationId, section: match[2] as WorkspaceSettingsSection, projectId: positiveId(new URLSearchParams(query).get('project')) }
}

function projectContext(projectId?: Project['id']) {
  return projectId === undefined ? '' : '?project=' + projectId
}

export function assistantHref(organizationId: Organization['id'], sessionId?: AssistantSession['sessionId'], projectId?: Project['id']) {
  return organizationHref(organizationId) + '/assistant' + (sessionId ? '/sessions/' + sessionId : projectContext(projectId))
}

export function readAssistantLocation(hash: string) {
  const [path, query] = hash.split('?')
  const match = /^#\/organizations\/([1-9]\d*)\/assistant(?:\/sessions\/([0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}))?$/i.exec(path)
  if (!match) return null
  const organizationId = positiveId(match[1])
  if (organizationId === undefined) return null
  return { organizationId, sessionId: match[2] as AssistantSession['sessionId'] | undefined, projectId: positiveId(new URLSearchParams(query).get('project')) }
}

export function importHref(importId: IngestionImport['importId'] | 'new' = 'new') {
  return '#/imports/' + importId
}

export function readImportLocation(hash: string): IngestionImport['importId'] | 'new' | null {
  const match = /^#\/imports\/(new|[1-9]\d*)$/.exec(hash)
  if (!match) return null
  return match[1] === 'new' ? 'new' : positiveId(match[1]) ?? null
}
