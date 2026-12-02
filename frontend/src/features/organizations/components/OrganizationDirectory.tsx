import { Copy, t } from '../../../i18n'
import { Building2, ChevronRight, Plus } from 'lucide-react'
import type { Organization } from '../../../api/client'
import { projectHref } from '../../../shared/routing/workspaceLocation'
import { PageHeading } from '../../../shared/ui/PageHeading'
import { EmptyState, primaryButton } from '../../../shared/ui/ui'

export function OrganizationDirectory({ organizations, chooseOrganization = false, onNew }: {
  organizations: Organization[]
  chooseOrganization?: boolean
  onNew: () => void
}) {
  const empty = organizations.length === 0

  return (
    <section aria-labelledby="organizations-heading">
      <PageHeading id="organizations-heading" title={chooseOrganization && !empty ? t(Copy.Organizations.ChooseAnOrganization) : t(Copy.Organizations.Organizations)}
        actions={<button type="button" className={primaryButton} onClick={onNew}>
          <Plus size={16} aria-hidden />{t(Copy.Organizations.NewOrganization)}</button>} />
      {empty ? <div className="panel border-y border-line">
        <EmptyState title={t(Copy.Organizations.NoOrganizations)} description={t(Copy.Organizations.CreateAnOrganizationToAddProjects)} />
      </div> : <ul aria-label={t(Copy.Organizations.Organizations)} className="panel divide-y divide-line border-y border-line">
        {organizations.map(({ id, title }) => <li key={id}>
          <a href={projectHref(id)} className="grid min-h-16 grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-3 px-4 py-3 hover:bg-detail focus-visible:-outline-offset-2 sm:px-5">
            <Building2 size={19} strokeWidth={1.45} className="text-accent" aria-hidden />
            <span className="font-semibold wrap-anywhere">{title}</span>
            <ChevronRight className="text-muted" size={17} aria-hidden />
          </a>
        </li>)}
      </ul>}
    </section>
  )
}
