import { Copy, t } from '../../../i18n'
import { ChevronLeft } from 'lucide-react'
import { useEffect, useRef } from 'react'
import type { IngestionImport, Organization, TaskSnipperApi } from '../../../api/client'
import { organizationsHref } from '../../../shared/routing/workspaceLocation'
import { ImportForm } from './ImportForm'
import { ImportProgress } from './ImportProgress'

export function IngestionPanel({ api, scope, view, organizations, projectsHref, onAccepted, onOpenOrganization }: {
  api: TaskSnipperApi
  scope: string
  view: IngestionImport['importId'] | 'new'
  organizations: Organization[]
  projectsHref: string
  onAccepted: (id: IngestionImport['importId']) => void
  onOpenOrganization: (id: Organization['id']) => Promise<void>
}) {
  const title = useRef<HTMLHeadingElement>(null)
  useEffect(() => { title.current?.focus({ preventScroll: true }) }, [view])

  return (
    <section className="max-w-4xl">
      <a href={projectsHref} className="mb-3 inline-flex min-h-9 items-center gap-1 rounded-md px-2 text-sm font-medium text-accent hover:bg-wash">
        <ChevronLeft size={16} aria-hidden /> {projectsHref === organizationsHref ? t(Copy.Ingestion.AllOrganizations) : t(Copy.Ingestion.AllProjects)}
      </a>
      <h1 ref={title} tabIndex={-1} className="page-heading pb-4">
        {view === 'new' ? t(Copy.Ingestion.ImportOrganization) : t(Copy.Ingestion.ImportNumber, { id: view })}
      </h1>
      <div className={view === 'new' ? undefined : 'panel border border-line p-4 sm:p-6'}>
        {view === 'new' ? <ImportForm api={api} scope={scope} organizations={organizations} onAccepted={onAccepted} />
          : <ImportProgress key={view} api={api} scope={scope} id={view} onOpenOrganization={onOpenOrganization} />}
      </div>
    </section>
  )
}
