import { Copy, t } from '../i18n'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { lazy, Suspense, useState } from 'react'
import type { ReactNode } from 'react'
import type { CurrentAccount, Organization, TaskSnipperApi } from '../api/client'
import { AnalyticsPanel } from '../features/analytics/components/AnalyticsPanel'
import { IngestionPanel } from '../features/ingestion/components/IngestionPanel'
import { OrganizationDirectory } from '../features/organizations/components/OrganizationDirectory'
import { ProjectDirectory } from '../features/projects/components/ProjectDirectory'
import { analyticsHref, readAnalyticsLocation } from '../features/analytics/analyticsLocation'
import type { AnalyticsLocation } from '../features/analytics/analyticsLocation'
import { useAnalyticsReports } from '../features/analytics/analyticsReports'
import { useIssueUpdates } from '../features/issues/useIssueUpdates'
import { useWorkspaceLocation } from './useWorkspaceLocation'
import { ProjectIssues } from '../features/issues/components/ProjectIssues'
import { WorkspaceManagement } from '../features/workspace/components/WorkspaceManagement'
import { CreateOrganizationForm, CreateProjectForm } from '../features/workspace/components/CreateWorkspaceForms'
import type { WorkspaceSection } from '../features/workspace/components/WorkspaceManagement'
import {
  assistantHref, importHref, organizationsHref, projectHref,
  readAssistantLocation, readImportLocation, readProjectLocation, readSettingsLocation, settingsHref,
} from '../shared/routing/workspaceLocation'
import { EmptyState, ErrorState, LoadingRows, Modal, secondaryButton } from '../shared/ui/ui'
import { ReportNotice } from '../features/analytics/components/ReportNotice'
import { WorkspaceShell } from './WorkspaceShell'
import type { WorkspaceView } from './WorkspaceShell'
import type { Mode } from './connection'

const AssistantPanel = lazy(() => import('../features/assistant/components/AssistantPanel'))

export function Workspace({ api, scope, source, mode, account, sessionActions, onAccessChanged, openSettings }: {
  api: TaskSnipperApi
  scope: string
  source: string
  mode: Mode
  account?: CurrentAccount
  sessionActions?: ReactNode
  onAccessChanged?: () => void
  openSettings: () => void
}) {
  const [directoryPages, setDirectoryPages] = useState<Partial<Record<Organization['id'], number>>>({})
  const { hash, navigate } = useWorkspaceLocation()
  const analyticsLocation = readAnalyticsLocation(hash)
  const projectLocation = readProjectLocation(hash)
  const settingsLocation = readSettingsLocation(hash)
  const assistantLocation = readAssistantLocation(hash)
  const ingestionView = readImportLocation(hash)
  const manage = analyticsLocation ? 'analytics' : settingsLocation?.section
  const [creating, setCreating] = useState<'organization' | 'project' | null>(null)
  const organizationsKey = [scope, 'organizations']
  const organizations = useQuery({ queryKey: organizationsKey, queryFn: () => api.listOrganizations() })
  const availableOrganizations = organizations.data ?? []
  const scopedOrganization = projectLocation?.organizationId ?? settingsLocation?.organizationId
    ?? analyticsLocation?.organizationId ?? assistantLocation?.organizationId
  const organization = availableOrganizations.find((item) => item.id === scopedOrganization)
  const organizationId = organization?.id
  const openReportId = typeof analyticsLocation?.view === 'number' ? analyticsLocation.view : null
  const { list: reports, notification, dismiss, markViewed } = useAnalyticsReports(api, scope, organizationId, source, openReportId)
  const queryClient = useQueryClient()

  useIssueUpdates(api, scope, organizationId)

  const projectsKey = [scope, 'projects', organizationId]
  const catalog = useQuery({
    queryKey: [...projectsKey, 'catalog'],
    queryFn: ({ signal }) => organizationId === undefined ? Promise.resolve([]) : api.listProjects(organizationId, signal),
    enabled: organizationId !== undefined && (manage === 'project' || manage === 'analytics'),
  })
  const availableProjects = catalog.data ?? []
  const requestedProjectId = projectLocation?.projectId ?? settingsLocation?.projectId
  const projectQuery = useQuery({
    queryKey: [scope, 'project', requestedProjectId],
    queryFn: () => requestedProjectId === undefined ? Promise.resolve(undefined) : api.getProject(requestedProjectId),
    enabled: requestedProjectId !== undefined && organizationId !== undefined,
  })
  const project = projectQuery.data?.organizationId === organizationId ? projectQuery.data : undefined
  const managedProject = project ?? availableProjects.find(({ id }) => id === requestedProjectId)
  const allProjectsHref = organizationId === undefined ? organizationsHref : projectHref(organizationId)

  function navigateAnalytics(location: AnalyticsLocation, replace = false) {
    navigate(analyticsHref(location.organizationId, location.view), replace)
  }

  function changeSection(section: WorkspaceSection | null) {
    if (organizationId === undefined) return
    if (section === 'analytics') navigateAnalytics({ organizationId, view: null })
    else if (section) navigate(settingsHref(organizationId, section, requestedProjectId))
    else navigate(projectHref(organizationId, project ? requestedProjectId : undefined))
  }

  async function saveToList<Item extends { id: number }>(key: readonly unknown[], item: Item | null, id = item?.id) {
    await queryClient.cancelQueries({ queryKey: key })
    queryClient.setQueryData<Item[]>(key, (cached = []) => {
      if (!item) return cached.filter((entry) => entry.id !== id)
      return cached.some((entry) => entry.id === item.id)
        ? cached.map((entry) => entry.id === item.id ? item : entry)
        : [...cached, item]
    })
    void queryClient.invalidateQueries({ queryKey: key })
  }

  const active: WorkspaceView = ingestionView !== null ? 'imports' : assistantLocation ? 'assistant'
    : analyticsLocation ? 'analytics' : manage ? 'settings' : organization ? 'projects' : 'organizations'

  function changeOrganization(id: number) {
    if (analyticsLocation) navigateAnalytics({ organizationId: id, view: null })
    else if (assistantLocation) navigate(assistantHref(id))
    else if (settingsLocation) navigate(settingsHref(id, settingsLocation.section))
    else navigate(projectHref(id))
  }

  return (
    <WorkspaceShell mode={mode} active={active} organization={organization} organizations={availableOrganizations}
      onOrganizationChange={changeOrganization} project={managedProject} projectOptions={availableProjects}
      onProjectChange={manage === 'project' && organizationId !== undefined
        ? (id) => navigate(settingsHref(organizationId, 'project', id)) : undefined}
      assistantProjectId={project?.id} sessionActions={sessionActions} openSettings={openSettings}>
        <ReportNotice report={notification} inline={Boolean(assistantLocation)} onDismiss={dismiss}
          onOpen={(id) => {
            if (organizationId !== undefined) navigateAnalytics({ organizationId, view: id })
          }} />
        {organizations.isError && <ErrorState error={organizations.error} retry={() => void organizations.refetch()} />}
        {catalog.isError && <ErrorState error={catalog.error} retry={() => void catalog.refetch()} />}
        {ingestionView !== null ? <IngestionPanel api={api} scope={scope} view={ingestionView} organizations={availableOrganizations}
          projectsHref={allProjectsHref} onAccepted={(id) => {
            if (window.location.hash === importHref()) navigate(importHref(id), true)
          }}
          onOpenOrganization={async (id) => {
            const item = await api.getOrganization(id)
            await saveToList(organizationsKey, item)
            await queryClient.invalidateQueries({ queryKey: [scope, 'projects', id] })
            if (window.location.hash === importHref(ingestionView)) {
              navigate(projectHref(id))
            }
          }} />
          : assistantLocation && organization ? <Suspense fallback={<LoadingRows />}>
            <AssistantPanel key={organization.id} api={api} scope={scope} organization={organization}
              sessionId={assistantLocation.sessionId} projectId={assistantLocation.projectId} hasNotice={Boolean(notification)}
              onShowSession={(id) => navigate(assistantHref(organization.id, id))}
              onSelectProject={(id) => navigate(assistantHref(organization.id, undefined, id), true)} onConnect={openSettings} />
          </Suspense>
          : organization && manage ? <WorkspaceManagement api={api} scope={scope} organization={organization} project={managedProject}
          projectLoading={manage === 'project' && (requestedProjectId === undefined ? catalog.isPending : projectQuery.isPending)}
          projectUnavailable={requestedProjectId !== undefined && !managedProject && !projectQuery.isPending}
          hasProjects={availableProjects.length > 0}
          analytics={analyticsLocation && <AnalyticsPanel key={organization.id} api={api} scope={scope} organization={organization}
            projects={availableProjects} list={reports} view={analyticsLocation.view} onViewed={markViewed}
            onRequested={(reportId) => {
              const current = readAnalyticsLocation(window.location.hash)
              if (current?.organizationId === organization.id && current.view === 'new') {
                navigateAnalytics({ organizationId: organization.id, view: reportId }, true)
              }
            }} />}
          canInvite={Boolean(account?.memberships.some(({ organizationId, roles }) => organizationId === organization.id && roles.includes('admin')))}
          onAccessChanged={onAccessChanged} section={manage} onSectionChange={changeSection} onNewOrganization={() => setCreating('organization')} onNewProject={() => setCreating('project')}
          onOrganizationChange={async (item) => {
            await saveToList(organizationsKey, item, organization.id)
            if (!item) navigate(organizationsHref)
          }}
          onProjectChange={async (item) => {
            void queryClient.invalidateQueries({ queryKey: projectsKey })
            if (!item) navigate(projectHref(organization.id))
          }} />
          : organizations.isPending ? <LoadingRows />
          : !organization ? !organizations.isError && (scopedOrganization !== undefined
            ? <EmptyState heading="h1" title={t(Copy.Workspace.OrganizationUnavailable)} description={t(Copy.Workspace.ThisOrganizationCouldNotBeOpened)}
              action={<a href={organizationsHref} className={secondaryButton}>{t(Copy.Workspace.AllOrganizations)}</a>} />
            : <OrganizationDirectory organizations={availableOrganizations} chooseOrganization={mode === 'api'}
              onNew={() => setCreating('organization')} />)
          : requestedProjectId === undefined ? <ProjectDirectory key={organization.id} api={api} scope={scope} organization={organization}
            page={directoryPages[organization.id] ?? 1}
            onPage={(page) => setDirectoryPages((current) => ({ ...current, [organization.id]: page }))}
            onNew={() => setCreating('project')} onManageUsers={() => changeSection('users')} />
          : project ? <ProjectIssues key={project.id} api={api} scope={scope} mode={mode} project={project} allProjectsHref={allProjectsHref}
            issueShortId={projectLocation?.issueShortId} onCloseIssue={() => navigate(projectHref(project.organizationId, project.id))} />
          : projectQuery.isPending ? <LoadingRows />
          : <>
            <EmptyState heading="h1" title={t(Copy.Workspace.ProjectUnavailable)} description={t(Copy.Workspace.ThisProjectCouldNotBeOpened)}
              action={<a href={allProjectsHref} className={secondaryButton}>{t(Copy.Workspace.AllProjects)}</a>} />
            {projectQuery.isError && <ErrorState error={projectQuery.error} retry={() => void projectQuery.refetch()} />}
          </>}
      <Modal open={creating === 'organization'} title={t(Copy.Workspace.NewOrganization)} onClose={() => setCreating(null)}>
        <CreateOrganizationForm api={api} onCreated={async (item) => {
          await saveToList(organizationsKey, item)
          setCreating(null)
          navigate(projectHref(item.id))
        }} />
      </Modal>
      {organization && <Modal open={creating === 'project'} title={t(Copy.Workspace.NewProject)} onClose={() => setCreating(null)}>
        <CreateProjectForm api={api} organization={organization} onCreated={async (item) => {
          queryClient.setQueryData([scope, 'project', item.id], item)
          void queryClient.invalidateQueries({ queryKey: projectsKey })
          setCreating(null)
          navigate(projectHref(item.organizationId, item.id))
        }} />
      </Modal>}
    </WorkspaceShell>
  )
}
