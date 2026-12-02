import { Copy, t } from '../../../i18n'
import { Plus } from 'lucide-react'
import type { ReactNode } from 'react'
import { IndexingStatus } from '../../assistant/components/IndexingStatus'
import { OrganizationInvitations } from './OrganizationInvitations'
import type { Organization, Project, TaskSnipperApi } from '../../../api/client'
import { EmptyState, LoadingRows, primaryButton } from '../../../shared/ui/ui'
import { OrganizationPanel } from './OrganizationSettings'
import { ProjectPanel } from './ProjectSettings'
import { UsersPanel } from './WorkspaceUsers'

export type WorkspaceSection = 'organization' | 'project' | 'users' | 'analytics'

import { PageHeading } from '../../../shared/ui/PageHeading'

const workspaceSections = [
  { id: 'organization', label: t(Copy.Workspace.Organization) },
  { id: 'project', label: t(Copy.Workspace.Project) },
  { id: 'users', label: t(Copy.Workspace.Users) },
  ] as const

export function WorkspaceManagement({
  api, scope, organization, project, projectLoading, projectUnavailable, hasProjects, analytics, section, onSectionChange, onNewOrganization, onNewProject,
  onOrganizationChange, onProjectChange, canInvite, onAccessChanged,
}: {
  api: TaskSnipperApi
  scope: string
  organization: Organization
  project?: Project
  projectLoading: boolean
  projectUnavailable: boolean
  hasProjects: boolean
  analytics: ReactNode
  section: WorkspaceSection
  onSectionChange: (section: WorkspaceSection) => void
  onNewOrganization: () => void
  onNewProject: () => void
  onOrganizationChange: (item: Organization | null) => void | Promise<void>
  onProjectChange: (item: Project | null) => void | Promise<void>
  canInvite: boolean
  onAccessChanged?: () => void
}) {
  return (
    <div className={section === 'analytics' ? '' : 'max-w-3xl'}>
      <PageHeading title={section === 'analytics' ? t(Copy.Workspace.Analytics) : section === 'project' ? t(Copy.Workspace.ProjectSettings) : section === 'users' ? t(Copy.Workspace.WorkspaceUsers) : t(Copy.Workspace.ManageWorkspace)} />
      {section !== 'analytics' && <nav aria-label={t(Copy.Workspace.WorkspaceManagement)} className="mb-5 inline-flex max-w-full flex-wrap gap-0.5 rounded-lg bg-wash p-0.5">
        {workspaceSections.map(({ id, label }) => (
          <button key={id} type="button" aria-current={section === id ? 'page' : undefined}
            className="min-h-9 rounded-md px-2.5 text-sm font-medium text-muted hover:bg-detail hover:text-ink aria-[current=page]:bg-surface aria-[current=page]:font-semibold aria-[current=page]:text-accent sm:px-3"
            onClick={() => onSectionChange(id)}>{label}</button>
        ))}
      </nav>}
      {section === 'organization' && api.getIssueIndexStatus && <IndexingStatus
        scope={scope} organizationId={organization.id} getStatus={api.getIssueIndexStatus} />}
      {section === 'analytics' ? analytics : <section className="panel rounded-xl border border-line p-4 sm:p-6">
        {section === 'organization' && <OrganizationPanel api={api} scope={scope} id={organization.id}
          onNew={onNewOrganization} onChanged={onOrganizationChange} />}
        {section === 'project' && (project
          ? <ProjectPanel key={project.id} api={api} scope={scope} id={project.id} onChanged={onProjectChange} />
          : projectLoading ? <LoadingRows count={2} />
          : projectUnavailable ? <EmptyState title={t(Copy.Workspace.ProjectUnavailable)} description={t(Copy.Workspace.ChooseAProjectFromThisOrganization)} />
          : hasProjects ? <EmptyState title={t(Copy.Workspace.ChooseAProject)} description={t(Copy.Workspace.SelectAProjectInTheWorkspaceMenu)} />
          : <EmptyState title={t(Copy.Workspace.NoProjects)} description={t(Copy.Workspace.CreateAProjectToAddTasks)}
            action={<button type="button" className={primaryButton} onClick={onNewProject}><Plus size={16} aria-hidden />{" " + t(Copy.Workspace.NewProject)}</button>} />)}
        {section === 'users' && <>
          <UsersPanel key={organization.id} api={api} organization={organization}
            canRevoke={canInvite} onAccessChanged={onAccessChanged} />
          {canInvite && api.auth && <OrganizationInvitations key={organization.id} auth={api.auth}
            scope={scope} organizationId={organization.id} />}
        </>}
      </section>}
    </div>
  )
}
