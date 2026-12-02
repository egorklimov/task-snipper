import { Copy, t } from '../../../i18n'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Ellipsis } from 'lucide-react'
import { useRef, useState } from 'react'
import type { FormEvent } from 'react'
import type { Issue, IssueUpdate, TaskSnipperApi } from '../../../api/client'
import { TagField } from './TagField'
import { TaskDropdown } from './TaskDropdown'
import { manualIssueTags, sameTags, tagValues } from '../tagValues'
import type { TagDraft } from '../tagValues'
import { ConfirmDelete, ErrorState, Modal, fieldControl, iconButton, primaryButton, secondaryButton } from '../../../shared/ui/ui'

export type TaskFieldsValue = { title: string; description: string; tags: TagDraft }

export function TaskFields({ values, onChange, focus = 'title' }: {
  values: TaskFieldsValue
  onChange: (value: TaskFieldsValue) => void
  focus?: 'title' | 'tags'
}) {
  return (
    <>
      <label className="grid gap-1.5 font-medium">{t(Copy.Issues.Title)}<input className={fieldControl} placeholder={t(Copy.Issues.EnterAShortTitle)} value={values.title} required autoFocus={focus === 'title'}
          onChange={(event) => onChange({ ...values, title: event.currentTarget.value })} />
      </label>
      <label className="grid gap-1.5 font-medium">{t(Copy.Issues.Description)}<textarea className={fieldControl} placeholder={t(Copy.Issues.WhatNeedsToBeDone)} rows={4} value={values.description}
          onChange={(event) => onChange({ ...values, description: event.currentTarget.value })} />
      </label>
      <TagField label={t(Copy.Issues.ManualTags)} autoFocus={focus === 'tags'} value={values.tags} onChange={(tags) => onChange({ ...values, tags })} />
    </>
  )
}

export function IssueActions({ api, scope, issue, issueHref, onFeedback, onDeleted }: {
  api: TaskSnipperApi
  issue: Issue
  scope: string
  issueHref: string
  onFeedback: (message: string) => void
  onDeleted: () => Promise<void>
}) {
  const [action, setAction] = useState<'link' | 'delete' | null>(null)
  const trigger = useRef<HTMLElement>(null)

  function close() {
    setAction(null)
    window.requestAnimationFrame(() => trigger.current?.focus())
  }

  async function copyLink() {
    try {
      await navigator.clipboard.writeText(new URL(issueHref, window.location.href).href)
      onFeedback('Link copied.')
    } catch {
      onFeedback('Copy the link from the address bar.')
    }
  }

  return (
    <>
      <TaskDropdown label={t(Copy.Issues.TaskActions)} summary={<Ellipsis size={17} aria-hidden />} summaryClassName={iconButton} triggerRef={trigger}>
        {(closeMenu) => <>
          <button type="button" className="min-h-9 rounded-md px-2.5 text-left hover:bg-wash"
            onClick={() => { closeMenu(); void copyLink() }}>{t(Copy.Issues.CopyLink)}</button>
          <button type="button" className="min-h-9 rounded-md px-2.5 text-left hover:bg-wash" onClick={() => { closeMenu(); setAction('link') }}>{t(Copy.Issues.LinkTask)}</button>
          <button type="button" className="min-h-9 rounded-md px-2.5 text-left text-red-800 hover:bg-red-50" onClick={() => { closeMenu(); setAction('delete') }}>{t(Copy.Issues.DeleteTask)}</button>
        </>}
      </TaskDropdown>
      <Modal open={action === 'link'} title={t(Copy.Issues.LinkTask)} onClose={close}>
        <LinkTask api={api} scope={scope} issue={issue} onLinked={() => { onFeedback('Task linked.'); close() }} />
      </Modal>
      {action === 'delete' && <ConfirmDelete kind="task" name={issue.title} description={t(Copy.Issues.ThisRemovesTheTaskAndItsComments)}
        onClose={close} remove={() => api.deleteIssue(issue.id)} onDeleted={onDeleted} />}
    </>
  )
}

export function EditTask({ api, issue, id, focus, onSaved, onCancel }: {
  api: TaskSnipperApi
  issue: Issue
  id: string
  focus: 'title' | 'tags'
  onSaved: (item: Issue) => Promise<void>
  onCancel: () => void
}) {
  const [initial] = useState(() => ({ title: issue.title, description: issue.description, tags: manualIssueTags(issue) }))
  const [values, setValues] = useState<TaskFieldsValue>(() => ({
    title: initial.title, description: initial.description, tags: { tags: initial.tags, input: '' },
  }))
  const mutation = useMutation({ mutationFn: (body: IssueUpdate) => api.updateIssue(issue.id, body), onSuccess: onSaved })
  const title = values.title.trim()
  const description = values.description.trim()
  const tags = tagValues(values.tags)
  const patch: IssueUpdate = {
    ...(title !== initial.title && { title }),
    ...(values.description !== initial.description && { description }),
    ...(!sameTags(tags, initial.tags) && { tags }),
  }
  const canSave = Boolean(title) && Object.keys(patch).length > 0

  return (
    <form id={id} aria-label={t(Copy.Issues.EditTask)} className="grid gap-4 border-t border-line pt-4" onSubmit={(event) => {
      event.preventDefault()
      if (canSave && !mutation.isPending) mutation.mutate(patch)
    }}>
      <TaskFields values={values} onChange={setValues} focus={focus} />
      {mutation.isError && <ErrorState error={mutation.error} />}
      <div className="flex flex-wrap justify-end gap-2">
        <button type="button" className={secondaryButton} disabled={mutation.isPending} onClick={onCancel}>{t(Copy.Issues.Cancel)}</button>
        <button type="submit" className={primaryButton} disabled={!canSave || mutation.isPending}>
          {mutation.isPending ? t(Copy.Issues.Saving) : t(Copy.Issues.SaveTask)}
        </button>
      </div>
    </form>
  )
}

function LinkTask({ api, scope, issue, onLinked }: {
  api: TaskSnipperApi
  issue: Issue
  scope: string
  onLinked: () => void
}) {
  const [target, setTarget] = useState('')
  const [linkType, setLinkType] = useState('relates_to')
  const [comment, setComment] = useState('')
  const candidates = useQuery({ queryKey: [scope, 'issues', issue.projectId, 'all'],
    queryFn: ({ signal }) => api.listIssues(issue.projectId, undefined, signal) })
  const choices = (candidates.data ?? []).filter((candidate) => candidate.id !== issue.id)
  const targetId = Number(target)
  const validTarget = /^\d+$/.test(target) && Number.isSafeInteger(targetId) && targetId > 0 && targetId !== issue.id
  const mutation = useMutation({
    mutationFn: () => api.linkIssues(issue.id, { targetIssueId: targetId, linkType: linkType.trim(), comment: comment.trim() }),
    onSuccess: onLinked,
  })

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (validTarget && linkType.trim() && !mutation.isPending) mutation.mutate()
  }

  return (
    <form className="grid gap-4" onSubmit={submit}>
      <p className="text-muted wrap-anywhere">{issue.shortId} · {issue.title}</p>
      {candidates.isError && <ErrorState error={candidates.error} retry={() => void candidates.refetch()} />}
      {choices.length > 0 && <label className="grid gap-1.5 font-medium">{t(Copy.Issues.ChooseATaskInThisProject)}<select className={fieldControl} value={choices.some((item) => item.id === targetId) ? targetId : ''}
          onChange={(event) => setTarget(event.currentTarget.value)}>
          <option value="">{t(Copy.Issues.SelectATask)}</option>
          {choices.map(({ id, shortId, title }) => <option key={id} value={id}>{shortId} · {title}</option>)}
        </select>
      </label>}
      <label className="grid gap-1.5 font-medium">{t(Copy.Issues.TargetTaskId)}<input className={fieldControl} value={target} inputMode="numeric" pattern="[0-9]+" required
          onChange={(event) => setTarget(event.currentTarget.value)} />
      </label>
      {target && !validTarget && <p className="text-red-800">{t(Copy.Issues.EnterTheNumericIdOfAnotherTask)}</p>}
      <label className="grid gap-1.5 font-medium">{t(Copy.Issues.LinkType)}<input className={fieldControl} value={linkType} required onChange={(event) => setLinkType(event.currentTarget.value)} />
      </label>
      <label className="grid gap-1.5 font-medium">{t(Copy.Issues.LinkComment)}<textarea className={fieldControl} value={comment} rows={2} onChange={(event) => setComment(event.currentTarget.value)} />
      </label>
      {mutation.isError && <ErrorState error={mutation.error} />}
      <button type="submit" className={primaryButton + ' justify-self-end'} disabled={!validTarget || !linkType.trim() || mutation.isPending}>
        {mutation.isPending ? t(Copy.Issues.Linking) : t(Copy.Issues.CreateLink)}
      </button>
    </form>
  )
}
