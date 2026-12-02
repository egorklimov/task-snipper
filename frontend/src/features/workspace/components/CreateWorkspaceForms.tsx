import { Copy, t } from '../../../i18n'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { TagField } from '../../issues/components/TagField'
import { tagValues } from '../../issues/tagValues'
import type { TagDraft } from '../../issues/tagValues'
import type { Organization, Project, TaskSnipperApi } from '../../../api/client'
import { ErrorState, fieldControl, primaryButton, useIdempotentCreate } from '../../../shared/ui/ui'

export function CreateOrganizationForm({ api, onCreated }: {
  api: TaskSnipperApi
  onCreated: (organization: Organization) => void | Promise<void>
}) {
  const [title, setTitle] = useState('')
  const mutation = useIdempotentCreate(api.createOrganization, onCreated)

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (title.trim() && !mutation.isPending) mutation.mutate({ title: title.trim() })
  }

  return (
    <form onSubmit={submit} className="grid gap-4">
      <label className="grid gap-1.5 font-medium">{t(Copy.Workspace.OrganizationName)}<input className={fieldControl} value={title} onChange={(event) => setTitle(event.currentTarget.value)} required autoFocus />
      </label>
      {mutation.isError && <ErrorState error={mutation.error} />}
      <button type="submit" className={primaryButton + ' justify-self-end'} disabled={!title.trim() || mutation.isPending}>
        {mutation.isPending ? t(Copy.Workspace.Creating) : t(Copy.Workspace.CreateOrganization)}
      </button>
    </form>
  )
}

export function CreateProjectForm({ api, organization, onCreated }: {
  api: TaskSnipperApi
  organization: Organization
  onCreated: (project: Project) => void | Promise<void>
}) {
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [tags, setTags] = useState<TagDraft>({ tags: [], input: '' })
  const mutation = useIdempotentCreate(api.createProject, onCreated)

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!title.trim() || mutation.isPending) return
    const allowedTags = tagValues(tags)
    mutation.mutate({
      organizationId: organization.id,
      ...(allowedTags.length > 0 && { allowedTags }),
      title: title.trim(),
      ...(description.trim() && { description: description.trim() }),
    })
  }

  return (
    <form onSubmit={submit} className="grid gap-4">
      <p className="text-muted wrap-anywhere">{organization.title}</p>
      <label className="grid gap-1.5 font-medium">{t(Copy.Workspace.ProjectName)}<input className={fieldControl} value={title} onChange={(event) => setTitle(event.currentTarget.value)} required autoFocus />
      </label>
      <label className="grid gap-1.5 font-medium">{t(Copy.Workspace.Description)}<textarea className={fieldControl} rows={3} value={description} onChange={(event) => setDescription(event.currentTarget.value)} />
      </label>
      <TagField label={t(Copy.Workspace.AllowedTags)} hint={t(Copy.Workspace.UsedForAutomaticTagging)} value={tags} onChange={setTags} />
      {mutation.isError && <ErrorState error={mutation.error} />}
      <button type="submit" className={primaryButton + ' justify-self-end'} disabled={!title.trim() || mutation.isPending}>
        {mutation.isPending ? t(Copy.Workspace.Creating) : t(Copy.Workspace.CreateProject)}
      </button>
    </form>
  )
}
