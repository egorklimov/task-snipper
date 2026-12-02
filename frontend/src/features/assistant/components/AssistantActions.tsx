import { Copy, t } from '../../../i18n'
import { useState } from 'react'
import type { AssistantIssueDraft, AssistantSessionTurn, Organization } from '../../../api/client'
import { projectHref } from '../../../shared/routing/workspaceLocation'
import { StatusLabel, fieldControl, primaryButton, taskCount } from '../../../shared/ui/ui'

export function ProjectProgress({ block, organizationId }: {
  block: Extract<AssistantSessionTurn['blocks'][number], { type: 'project_progress' }>
  organizationId: Organization['id']
}) {
  const counts = Object.entries(block.countsByStatus).sort(([firstStatus, firstCount], [secondStatus, secondCount]) =>
    secondCount - firstCount || firstStatus.localeCompare(secondStatus))

  return (
    <section className="min-w-0 overflow-hidden rounded-lg border border-line bg-surface" aria-label={t(Copy.Assistant.ProjectProgress)}>
      <div className="flex flex-wrap items-baseline justify-between gap-2 px-3 py-2.5">
        <a href={projectHref(organizationId, block.projectId)} className="font-semibold text-accent wrap-anywhere hover:underline">{block.title}</a>
        <span className="text-sm text-muted tabular-nums">{taskCount(block.totalIssues)}</span>
      </div>
      {counts.length > 0 && <dl className="grid gap-2 border-t border-line px-3 py-2.5">
        {counts.map(([status, count]) => (
          <div key={status} className="grid grid-cols-[minmax(0,1.3fr)_minmax(1.5rem,2fr)_auto] items-center gap-2">
            <dt className="min-w-0"><StatusLabel status={status} /></dt>
            <dd className="col-span-2 grid grid-cols-[minmax(0,1fr)_auto] items-center gap-2">
              <span aria-hidden className="h-1.5 overflow-hidden rounded-full bg-wash">
                <span className="block h-full rounded-full bg-accent/70" style={{ width: Math.min(100, count * 100 / Math.max(1, block.totalIssues)) + '%' }} />
              </span>
              <span className="min-w-[4ch] text-right text-sm font-medium tabular-nums">{count}</span>
            </dd>
          </div>
        ))}
      </dl>}
    </section>
  )
}

export function IssueDraft({ draft, disabled, onConfirm }: {
  draft: AssistantIssueDraft
  disabled: boolean
  onConfirm: (draft: AssistantIssueDraft) => void
}) {
  const [title, setTitle] = useState(draft.title)
  const [description, setDescription] = useState(draft.description)

  return (
    <form className="grid gap-2 rounded-lg border border-line bg-surface p-3" aria-label={t(Copy.Assistant.TaskDraft)} onSubmit={(event) => {
      event.preventDefault()
      if (title.trim() && !disabled) onConfirm({ ...draft, title: title.trim(), description })
    }}>
      <h3 className="text-sm font-semibold">{t(Copy.Assistant.TaskDraft)}</h3>
      <label className="grid gap-1 text-sm">{t(Copy.Assistant.Title)}<input className={fieldControl} value={title} onChange={(event) => setTitle(event.currentTarget.value)} maxLength={300} disabled={disabled} required />
      </label>
      <label className="grid gap-1 text-sm">{t(Copy.Assistant.Description)}<textarea className={fieldControl} value={description} onChange={(event) => setDescription(event.currentTarget.value)}
          maxLength={6000} rows={3} disabled={disabled} />
      </label>
      <button type="submit" className={primaryButton + ' justify-self-start'} disabled={disabled || !title.trim()}>{t(Copy.Assistant.CreateTask)}</button>
    </form>
  )
}
