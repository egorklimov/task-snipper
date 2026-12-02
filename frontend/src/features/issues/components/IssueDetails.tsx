import { Copy, t } from '../../../i18n'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ChevronDown, Pencil, X } from 'lucide-react'
import { useId, useRef, useState } from 'react'
import type { Issue, TaskSnipperApi } from '../../../api/client'
import { EditTask, IssueActions } from './IssueActions'
import { IssueTags } from './IssueTags'
import { TaskDropdown } from './TaskDropdown'
import { DateText, ErrorState, LoadingRows, StatusLabel, fieldControl, iconButton, primaryButton, secondaryButton, statusText } from '../../../shared/ui/ui'
import { Comments } from './IssueComments'

interface IssueDetailsProps {
  api: TaskSnipperApi
  scope: string
  mode: 'mock' | 'api'
  projectId: number
  issueId: number
  statuses: string[]
  statusOptionsLoading: boolean
  autoTaggingConfigured: boolean
  issueHref: string
  expectedShortId: Issue['shortId']
  onOpenStatuses: () => void
  onClose: () => void
  onStatusChanged: (status: string) => void
}

export function IssueDetails({ api, scope, mode, projectId, issueId, statuses, statusOptionsLoading, autoTaggingConfigured,
  issueHref, expectedShortId, onOpenStatuses, onClose, onStatusChanged }: IssueDetailsProps) {
  const client = useQueryClient()
  const detailKey = [scope, 'issue', issueId]
  const listKey = [scope, 'issues', projectId]
  const query = useQuery({ queryKey: detailKey, queryFn: ({ signal }) => api.getIssue(issueId, signal), refetchOnMount: 'always' })
  const [editing, setEditing] = useState<'title' | 'tags' | null>(null)
  const [feedback, setFeedback] = useState('')
  const editId = useId()
  const pencil = useRef<HTMLButtonElement>(null)
  const addTag = useRef<HTMLButtonElement>(null)
  const issue = !query.isError && query.data?.projectId === projectId && query.data.shortId === expectedShortId ? query.data : undefined

  function openEdit(focus: 'title' | 'tags') {
    setFeedback('')
    setEditing(focus)
  }

  async function saveIssue(updated: Issue) {
    await client.cancelQueries({ queryKey: detailKey })
    client.setQueryData(detailKey, updated)
    void client.invalidateQueries({ queryKey: detailKey })
    void client.invalidateQueries({ queryKey: listKey })
  }

  function closeEdit() {
    const trigger = editing === 'tags' ? addTag : pencil
    setEditing(null)
    window.requestAnimationFrame(() => trigger.current?.focus({ preventScroll: true }))
  }

  async function saveStatus(updated: Issue) {
    onStatusChanged(updated.status)
    await saveIssue(updated)
  }

  async function deleteIssue() {
    await client.cancelQueries({ queryKey: listKey })
    onClose()
    client.removeQueries({ queryKey: detailKey })
    client.removeQueries({ queryKey: [scope, 'comments', issueId] })
    void client.invalidateQueries({ queryKey: listKey })
  }

  return (
    <section aria-label={t(Copy.Issues.TaskDetails)} className="min-w-0">
      <header className="mb-4 grid min-w-0 gap-1">
        <div className="flex items-start justify-between gap-2">
          {issue ? <h2 className="min-w-0 pt-1 text-xl leading-tight font-[650] tracking-tight wrap-anywhere">{issue.title}</h2>
            : <span className="pt-1 font-medium">{t(Copy.Issues.TaskDetails)}</span>}
          <div className="-mr-2 flex shrink-0 items-center">
            {issue && !editing && <IssueActions api={api} scope={scope} issue={issue} issueHref={issueHref}
              onFeedback={setFeedback} onDeleted={deleteIssue} />}
            {issue && <button type="button" className={iconButton + ' aria-pressed:bg-selected aria-pressed:text-accent'} ref={pencil}
              aria-label={t(Copy.Issues.EditTask)} title={t(Copy.Issues.EditTask)} aria-pressed={editing !== null} aria-controls={editing ? editId : undefined}
              onClick={() => editing ? closeEdit() : openEdit('title')}>
              <Pencil size={16} aria-hidden />
            </button>}
            <button type="button" className={iconButton} onClick={onClose} aria-label={t(Copy.Issues.CloseTask)} title={t(Copy.Issues.CloseTask)}>
              <X size={16} aria-hidden />
            </button>
          </div>
        </div>
        {issue && <div className="flex min-w-0 flex-wrap gap-x-3 gap-y-1 text-xs text-muted tabular-nums">
          <span className="wrap-anywhere">{issue.shortId}{" " + t(Copy.Issues.Id2) + " "}{issue.id}</span>
          <span>{t(Copy.Issues.Created) + " "}<DateText iso={issue.createdAt} full /></span>
          {issue.updatedAt !== issue.createdAt && <span>{t(Copy.Issues.Updated) + " "}<DateText iso={issue.updatedAt} full /></span>}
        </div>}
      </header>

      {query.isError && <ErrorState error={query.error} retry={() => void query.refetch()} />}
      {query.isPending && <LoadingRows count={3} />}
      {query.isSuccess && !issue && <p className="text-muted">{t(Copy.Issues.TaskNotFound)}</p>}
      {issue && (editing
        ? <EditTask api={api} issue={issue} id={editId} focus={editing} onCancel={closeEdit} onSaved={async (updated) => {
          await saveIssue(updated)
          closeEdit()
        }} />
        : <div className="grid gap-4">
          {feedback && <p role="status" className="text-sm text-accent">{feedback}</p>}
          <IssueTags issue={issue} autoTaggingConfigured={autoTaggingConfigured} onAdd={() => openEdit('tags')} addButtonRef={addTag} />
          <StatusControl api={api} issue={issue} statuses={statuses} loading={statusOptionsLoading}
            onOpen={onOpenStatuses} onSaved={saveStatus} />
          <section aria-labelledby="description-heading">
            <h3 id="description-heading" className="font-semibold">{t(Copy.Issues.Description)}</h3>
            <p className="mt-1 whitespace-pre-wrap text-muted wrap-anywhere">{issue.description || 'No description.'}</p>
          </section>
          <Comments api={api} scope={scope} mode={mode} issueId={issueId} />
        </div>)}
    </section>
  )
}

function StatusControl({ api, issue, statuses, loading, onOpen, onSaved }: {
  api: TaskSnipperApi
  issue: Issue
  statuses: string[]
  loading: boolean
  onOpen: () => void
  onSaved: (issue: Issue) => Promise<void>
}) {
  const [custom, setCustom] = useState(false)
  const [draft, setDraft] = useState('')
  const trigger = useRef<HTMLElement>(null)
  const mutation = useMutation({
    mutationFn: (status: string) => api.changeStatus(issue.id, { status }),
    onSuccess: async (updated) => { await onSaved(updated); setCustom(false) },
  })
  const options = statuses.filter((status) => status && status !== issue.status)

  function setStatus(status: string) {
    if (!mutation.isPending && status && status !== issue.status) mutation.mutate(status)
  }

  return (
    <section className="min-w-0 rounded-lg bg-detail px-3 py-2" aria-label={t(Copy.Issues.TaskStatus)}>
      <div className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1">
        <span className="font-semibold">{t(Copy.Issues.Status)}</span>
        <TaskDropdown label={t(Copy.Issues.ChangeStatus, { status: statusText(issue.status) })} align="left" onOpen={onOpen} triggerRef={trigger}
          summaryClassName="inline-flex min-h-8 max-w-full items-center gap-1.5 rounded-md px-2 hover:bg-wash"
          summary={<><StatusLabel status={issue.status} /><ChevronDown size={14} className="shrink-0 text-muted" aria-hidden /></>}>
          {(close) => <>
            {options.map((status) => <button key={status} type="button" disabled={mutation.isPending}
              className="min-h-8 rounded px-2 text-left hover:bg-wash disabled:opacity-50"
              onClick={() => { close(); setStatus(status) }}>
              <StatusLabel status={status} />
            </button>)}
            {loading && <span className="px-2 py-1 text-xs text-muted">{t(Copy.Issues.Loading)}</span>}
            <button type="button" disabled={mutation.isPending} className="min-h-8 rounded px-2 text-left text-sm hover:bg-wash disabled:opacity-50"
              onClick={() => { close(); setDraft(''); setCustom(true) }}>{t(Copy.Issues.CustomStatus)}</button>
          </>}
        </TaskDropdown>
        {mutation.isPending && <span role="status" className="text-xs text-muted">{t(Copy.Issues.Saving)}</span>}
      </div>
      {custom && <form className="mt-2 grid gap-2" onSubmit={(event) => {
        event.preventDefault()
        setStatus(draft.trim())
      }}>
        <label className="grid gap-1 text-sm font-medium">{t(Copy.Issues.CustomStatus2)}<input className={fieldControl} value={draft} onChange={(event) => setDraft(event.currentTarget.value)}
            required disabled={mutation.isPending} autoFocus />
        </label>
        <div className="flex flex-wrap justify-end gap-2">
          <button type="button" className={secondaryButton} disabled={mutation.isPending} onClick={() => {
            setCustom(false)
            trigger.current?.focus({ preventScroll: true })
          }}>{t(Copy.Issues.Cancel)}</button>
          <button type="submit" className={primaryButton} disabled={mutation.isPending || !draft.trim() || draft.trim() === issue.status}>{t(Copy.Issues.SaveStatus)}</button>
        </div>
      </form>}
      {mutation.isError && <ErrorState error={mutation.error} />}
    </section>
  )
}
