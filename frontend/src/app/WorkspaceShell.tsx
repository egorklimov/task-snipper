import { Copy, t } from '../i18n'
import { BrandMark } from '../shared/ui/BrandMark'
import { Building2, ChartNoAxesColumn, ChevronRight, FolderKanban, Import, MessagesSquare, Settings2, SlidersHorizontal } from 'lucide-react'
import type { ReactNode } from 'react'
import type { Organization, Project } from '../api/client'
import { iconButton } from '../shared/ui/ui'
import { analyticsHref } from '../features/analytics/analyticsLocation'
import { assistantHref, importHref, organizationsHref, projectHref, settingsHref } from '../shared/routing/workspaceLocation'
import type { Mode } from './connection'

export type WorkspaceView = 'organizations' | 'projects' | 'analytics' | 'assistant' | 'settings' | 'imports'

export function WorkspaceShell({
  mode, active, organization, organizations, onOrganizationChange, project, projectOptions,
  onProjectChange, assistantProjectId, sessionActions, openSettings, children,
}: {
  mode: Mode
  active: WorkspaceView
  organization?: Organization
  organizations: Organization[]
  onOrganizationChange: (id: number) => void
  project?: Project
  projectOptions: Project[]
  onProjectChange?: (id: number) => void
  assistantProjectId?: number
  sessionActions?: ReactNode
  openSettings: () => void
  children: ReactNode
}) {
  const links = organization ? [
    { id: 'projects', title: 'Projects', href: projectHref(organization.id), Icon: FolderKanban },
    { id: 'analytics', title: 'Analytics', href: analyticsHref(organization.id), Icon: ChartNoAxesColumn },
    { id: 'assistant', title: 'Assistant', href: assistantHref(organization.id, undefined, assistantProjectId), Icon: MessagesSquare },
    { id: 'settings', title: 'Manage workspace', href: settingsHref(organization.id, 'organization'), Icon: SlidersHorizontal },
  ] : [
    { id: 'organizations', title: 'Organizations', href: organizationsHref, Icon: Building2 },
  ]

  return (
    <div className="workspace-shell">
      <a href="#main-content" className="skip-link" onClick={(event) => {
        event.preventDefault()
        document.getElementById('main-content')?.focus()
      }}>{t(Copy.Workspace.SkipToContent)}</a>
      <header className="masthead">
        <a href={organizationsHref} className="wordmark">
          <BrandMark />{t(Copy.Workspace.Tasksnipper)}</a>
        <div className="masthead-context">
          {organization && <>
            <a href={organizationsHref}>{t(Copy.Workspace.Organizations)}</a>
            <ChevronRight size={13} aria-hidden /><span>{organization.title}</span>
          </>}
        </div>
        <div className="masthead-actions">
          <span className="connection-indicator">
            <span aria-hidden />{mode === 'mock' ? t(Copy.Workspace.MockData) : t(Copy.Workspace.RestApi)}
          </span>
          {sessionActions}
          <button type="button" className={iconButton} aria-label={t(Copy.Workspace.ConnectionSettings)} title={t(Copy.Workspace.ConnectionSettings)} onClick={openSettings}>
            <Settings2 size={17} strokeWidth={1.6} aria-hidden />
          </button>
        </div>
      </header>
      <aside className="workspace-rail">
        {organization && <div className="workspace-picker">
          <label htmlFor="active-organization">{t(Copy.Workspace.Workspace)}</label>
          <select id="active-organization" className="rail-select" aria-label={t(Copy.Workspace.Organization)} value={organization.id}
            onChange={(event) => onOrganizationChange(Number(event.currentTarget.value))}>
            {organizations.map(({ id, title }) => <option key={id} value={id}>{title}</option>)}
          </select>
        </div>}
        {onProjectChange && projectOptions.length > 0 && <div className="workspace-picker">
          <label htmlFor="active-project">{t(Copy.Workspace.Project)}</label>
          <select id="active-project" className="rail-select" value={project?.id ?? ''}
            onChange={(event) => onProjectChange(Number(event.currentTarget.value))}>
            {!project && <option value="" disabled>{t(Copy.Workspace.ChooseProject)}</option>}
            {projectOptions.map(({ id, title }) => <option key={id} value={id}>{title}</option>)}
          </select>
        </div>}
        <nav className="workspace-nav" aria-label={t(Copy.Workspace.Workspace)}>
          {links.map(({ id, title, href, Icon }) =>
            <a key={id} href={href} aria-current={active === id ? 'page' : undefined}>
              <Icon size={16} strokeWidth={1.55} aria-hidden />{title}
            </a>
          )}
          <a href={importHref()} aria-current={active === 'imports' ? 'page' : undefined}>
            <Import size={16} strokeWidth={1.55} aria-hidden />{t(Copy.Workspace.ImportOrganization)}</a>
        </nav>
      </aside>
      <main id="main-content" tabIndex={-1} className="workspace-main">
        <div className="workspace-sheet">{children}</div>
      </main>
    </div>
  )
}
