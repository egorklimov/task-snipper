import { Copy, t } from '../../../i18n'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ChevronDown } from 'lucide-react'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { TagField } from '../../issues/components/TagField'
import { sameTags, tagValues } from '../../issues/tagValues'
import type { TagDraft } from '../../issues/tagValues'
import type { Project, ProjectUpdate, TaskSnipperApi } from '../../../api/client'
import { ConfirmDelete, ErrorState, LoadingRows, fieldControl, primaryButton, secondaryButton } from '../../../shared/ui/ui'

export function ProjectPanel({ api, scope, id, onChanged }: {
  api: TaskSnipperApi
  scope: string
  id: Project['id']
  onChanged: (item: Project | null) => void | Promise<void>
}) {
  const client = useQueryClient()
  const key = [scope, 'project', id]
  const query = useQuery({ queryKey: key, queryFn: () => api.getProject(id) })

  return (
    <section>
      {query.isPending ? <LoadingRows count={2} /> : query.isError
        ? <ErrorState error={query.error} retry={() => void query.refetch()} />
        : <ProjectEditor api={api} item={query.data} onChanged={async (item) => {
          if (item) client.setQueryData(key, item)
          else client.removeQueries({ queryKey: key })
          await onChanged(item)
        }} />}
    </section>
  )
}

function ProjectEditor({ api, item, onChanged }: {
  api: TaskSnipperApi
  item: Project
  onChanged: (item: Project | null) => void | Promise<void>
}) {
  const [title, setTitle] = useState(item.title)
  const [description, setDescription] = useState(item.description ?? '')
  const [tags, setTags] = useState<TagDraft>(() => ({ tags: item.allowedTags ?? [], input: '' }))
  const allowedTags = tagValues(tags)
  const taggingChanged = !sameTags(allowedTags, item.allowedTags ?? [])
  const [deleting, setDeleting] = useState(false)
  const mutation = useMutation({
    mutationFn: (operation: 'update' | 'replace') => {
      const values = { title: title.trim(), description: description.trim() }
      if (operation === 'replace') return api.replaceProject(item.id, { ...values, allowedTags })
      const patch: ProjectUpdate = {
        ...(values.title !== item.title && { title: values.title }),
        ...(values.description !== (item.description ?? '') && { description: values.description }),
        ...(taggingChanged && { allowedTags }),
      }
      return api.updateProject(item.id, patch)
    },
    onSuccess: async (updated) => {
      setTitle(updated.title)
      setDescription(updated.description ?? '')
      setTags({ tags: updated.allowedTags ?? [], input: '' })
      await onChanged(updated)
    },
  })
  const changed = title.trim() !== item.title || description.trim() !== (item.description ?? '') || taggingChanged

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const isReplace = (event.nativeEvent as SubmitEvent).submitter?.getAttribute('value') === 'replace'
    if (title.trim() && !mutation.isPending && (changed || isReplace)) mutation.mutate(isReplace ? 'replace' : 'update')
  }

  return (
    <>
      <h2 className="mb-5 text-xl font-semibold wrap-anywhere">{item.title}</h2>
      <form className="grid max-w-lg gap-4" onSubmit={submit}>
        <label className="grid gap-1.5 font-medium">{t(Copy.Workspace.ProjectName)}<input className={fieldControl} value={title} required onChange={(event) => setTitle(event.currentTarget.value)} />
        </label>
        <label className="grid gap-1.5 font-medium">{t(Copy.Workspace.Description)}<textarea rows={3} className={fieldControl} value={description} onChange={(event) => setDescription(event.currentTarget.value)} />
        </label>
        <TagField label={t(Copy.Workspace.AllowedTags)} hint={t(Copy.Workspace.UsedForAutomaticTagging)} value={tags} onChange={setTags} />
        {mutation.isError && <ErrorState error={mutation.error} />}
        {mutation.isSuccess && !changed && <p role="status" className="text-accent">{mutation.variables === 'replace' ? t(Copy.Workspace.ProjectReplaced) : t(Copy.Workspace.ProjectSaved)}</p>}
        <button type="submit" className={primaryButton + ' justify-self-start'} disabled={!title.trim() || !changed || mutation.isPending}>
          {mutation.isPending ? t(Copy.Workspace.Saving) : t(Copy.Workspace.SaveChanges)}
        </button>
        <details className="group mt-3 border-t border-line pt-3">
          <summary className="flex min-h-9 w-fit cursor-pointer list-none items-center gap-1.5 rounded-md px-1 text-sm font-medium text-muted hover:text-ink [&::-webkit-details-marker]:hidden">
            <ChevronDown size={15} className="-rotate-90 group-open:rotate-0" aria-hidden />{" " + t(Copy.Workspace.Advanced)}</summary>
          <div className="flex flex-wrap items-center gap-3 pt-1.5">
            <button type="submit" className={secondaryButton} value="replace" disabled={!title.trim() || mutation.isPending}>{t(Copy.Workspace.ReplaceProject)}</button>
            <button type="button" className="min-h-9 rounded-md px-2 font-medium text-red-800 underline-offset-4 hover:underline"
              onClick={() => setDeleting(true)}>{t(Copy.Workspace.DeleteProject)}</button>
          </div>
        </details>
      </form>
      {deleting && <ConfirmDelete kind="project" name={item.title} description={t(Copy.Workspace.ThisRemovesTheProjectFromTheWorkspace)}
        onClose={() => setDeleting(false)} remove={() => api.deleteProject(item.id)} onDeleted={() => onChanged(null)} />}
    </>
  )
}
