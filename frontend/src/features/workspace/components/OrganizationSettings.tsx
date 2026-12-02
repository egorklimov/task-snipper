import { Copy, t } from '../../../i18n'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Plus } from 'lucide-react'
import { useState } from 'react'
import type { Organization, TaskSnipperApi } from '../../../api/client'
import { ConfirmDelete, ErrorState, LoadingRows, fieldControl, primaryButton, secondaryButton } from '../../../shared/ui/ui'

function PanelHeading({ title, action, onClick }: { title: string; action: string; onClick: () => void }) {
  return <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
    <h2 className="text-xl font-semibold">{title}</h2>
    <button type="button" className={secondaryButton} onClick={onClick}><Plus size={16} aria-hidden />{action}</button>
  </div>
}

export function OrganizationPanel({ api, scope, id, onNew, onChanged }: {
  api: TaskSnipperApi
  scope: string
  id: Organization['id']
  onNew: () => void
  onChanged: (item: Organization | null) => void | Promise<void>
}) {
  const client = useQueryClient()
  const key = [scope, 'organization', id]
  const query = useQuery({ queryKey: key, queryFn: () => api.getOrganization(id) })

  return (
    <section>
      <PanelHeading title={t(Copy.Workspace.OrganizationDetails)} action="New organization" onClick={onNew} />
      {query.isPending ? <LoadingRows count={2} /> : query.isError
        ? <ErrorState error={query.error} retry={() => void query.refetch()} />
        : <OrganizationEditor key={id} api={api} item={query.data} onChanged={async (item) => {
          if (item) client.setQueryData(key, item)
          else client.removeQueries({ queryKey: key })
          await onChanged(item)
        }} />}
    </section>
  )
}

function OrganizationEditor({ api, item, onChanged }: {
  api: TaskSnipperApi
  item: Organization
  onChanged: (item: Organization | null) => void | Promise<void>
}) {
  const [title, setTitle] = useState(item.title)
  const [deleting, setDeleting] = useState(false)
  const mutation = useMutation({
    mutationFn: (title: string) => api.updateOrganization(item.id, { title }),
    onSuccess: async (updated) => { setTitle(updated.title); await onChanged(updated) },
  })
  const canSave = Boolean(title.trim()) && title.trim() !== item.title

  return (
    <>
      <form className="grid max-w-lg gap-3" onSubmit={(event) => {
        event.preventDefault()
        if (canSave && !mutation.isPending) mutation.mutate(title.trim())
      }}>
        <label className="grid gap-1.5 font-medium">{t(Copy.Workspace.OrganizationName)}<input className={fieldControl} value={title} required onChange={(event) => setTitle(event.currentTarget.value)} />
        </label>
        {mutation.isError && <ErrorState error={mutation.error} />}
        {mutation.isSuccess && <p role="status" className="text-accent">{t(Copy.Workspace.OrganizationSaved)}</p>}
        <button type="submit" className={primaryButton + ' justify-self-start'} disabled={!canSave || mutation.isPending}>
          {mutation.isPending ? t(Copy.Workspace.Saving) : t(Copy.Workspace.SaveChanges)}
        </button>
      </form>
      <div className="mt-7 border-t border-line pt-4">
        <button type="button" className="font-medium text-red-800 underline-offset-4 hover:underline" onClick={() => setDeleting(true)}>{t(Copy.Workspace.DeleteOrganization)}</button>
      </div>
      {deleting && <ConfirmDelete kind="organization" name={item.title} description={t(Copy.Workspace.ThisDeletesTheOrganizationAndItsAssociated)}
        onClose={() => setDeleting(false)} remove={() => api.deleteOrganization(item.id)} onDeleted={() => onChanged(null)} />}
    </>
  )
}
