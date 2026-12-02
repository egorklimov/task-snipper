import { Copy, t } from '../../../i18n'
import { useQuery } from '@tanstack/react-query'
import { ChevronRight, Folder, Pencil, Plus } from 'lucide-react'
import { useEffect, useRef } from 'react'
import type { Organization, TaskSnipperApi } from '../../../api/client'
import { projectHref, settingsHref } from '../../../shared/routing/workspaceLocation'
import { EmptyState, ErrorState, LoadingRows, PageNavigation, RefreshButton, iconButton, primaryButton, secondaryButton } from '../../../shared/ui/ui'

import { PageHeading } from '../../../shared/ui/PageHeading'

const pageSize = 25

export function ProjectDirectory({ api, scope, organization, page, onPage, onNew, onManageUsers }: {
  api: TaskSnipperApi
  scope: string
  organization: Organization
  page: number
  onPage: (page: number) => void
  onNew: () => void
  onManageUsers: () => void
}) {
  const heading = useRef<HTMLHeadingElement>(null)
  const query = useQuery({
    queryKey: [scope, 'projects', organization.id, page],
    queryFn: ({ signal }) => api.listProjectsPage(organization.id, { page, pageSize }, signal),
  })
  const data = query.data

  useEffect(() => {
    heading.current?.focus({ preventScroll: true })
  }, [])

  useEffect(() => {
    if (page > 1 && data?.items.length === 0 && !data.hasNext) onPage(page - 1)
  }, [data, onPage, page])

  function changePage(next: number) {
    onPage(next)
    heading.current?.scrollIntoView()
  }

  return (
    <section aria-labelledby="projects-heading">
      <PageHeading id="projects-heading" title={t(Copy.Projects.AllProjects)} headingRef={heading}
        actions={<button type="button" className={primaryButton} onClick={onNew}><Plus size={16} aria-hidden />{" " + t(Copy.Projects.NewProject)}</button>} />
      <div className="panel border-y border-line">
        <div className="flex min-h-11 items-center justify-between border-b border-line bg-detail px-3 sm:px-4">
          <span className="text-xs font-semibold text-muted">{t(Copy.Projects.Project)}</span>
          <RefreshButton label={t(Copy.Projects.RefreshProjects)} refreshing={query.isFetching} onClick={() => void query.refetch()} />
        </div>
        {query.isError && <div className="px-3"><ErrorState error={query.error} retry={() => void query.refetch()} /></div>}
        {query.isPending && <div className="px-3"><LoadingRows /></div>}
        {page === 1 && data?.items.length === 0 && <EmptyState title={t(Copy.Projects.NoProjectsYet)} description={t(Copy.Projects.CreateAProjectToAddTasks)}
          action={<button type="button" className={secondaryButton} onClick={onManageUsers}>{t(Copy.Projects.ManageUsers)}</button>} />}
        {Boolean(data?.items.length) && <ul aria-label={t(Copy.Projects.Projects)} className="divide-y divide-line">
          {data?.items.map((project) => <li key={project.id} className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-1 pr-2 sm:pr-3">
            <a href={projectHref(organization.id, project.id)}
              className="grid min-h-14 grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-3 px-3 py-3 hover:bg-detail focus-visible:-outline-offset-2 sm:px-4">
              <Folder size={17} strokeWidth={1.5} className="text-accent" aria-hidden />
              <div className="min-w-0">
                <p className="font-semibold wrap-anywhere">{project.title}</p>
                {project.description && <p className="line-clamp-1 text-sm text-muted wrap-anywhere">{project.description}</p>}
              </div>
              <ChevronRight size={16} className="text-muted" aria-hidden />
            </a>
            <a href={settingsHref(organization.id, 'project', project.id)} className={iconButton}
              aria-label={t(Copy.Projects.EditProjectNamed, { title: project.title })} title={t(Copy.Projects.EditProject)}>
              <Pencil size={16} aria-hidden />
            </a>
          </li>)}
        </ul>}
        <PageNavigation label={t(Copy.Projects.ProjectPages)} page={page} hasNext={data?.hasNext ?? false} onPage={changePage} />
      </div>
    </section>
  )
}
