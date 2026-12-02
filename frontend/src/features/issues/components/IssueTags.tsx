import { Copy, t } from '../../../i18n'
import { Plus, Sparkles } from 'lucide-react'
import type { Ref } from 'react'
import type { Issue } from '../../../api/client'
import { manualIssueTags } from '../tagValues'
import { tagTone } from '../tagTone'

const chip = 'inline-flex min-h-6 max-w-full items-center gap-1.5 rounded-full border px-2 py-0.5 text-xs leading-4 font-semibold wrap-anywhere'

function TagChips({ tags, automatic = false }: { tags: string[]; automatic?: boolean }) {
  return tags.map((tag) => (
    <li key={tag} className={chip + ' ' + tagTone(tag)}>
      {automatic
        ? <><Sparkles size={13} className="shrink-0" aria-hidden /><span className="sr-only">{t(Copy.Issues.AutomaticTag) + " "}</span></>
        : <span aria-hidden className="size-1.5 shrink-0 rounded-full bg-current" />}
      <span className="min-w-0 wrap-anywhere">{tag}</span>
    </li>
  ))
}

export function IssueTags({ issue, compact, autoTaggingConfigured = false, onAdd, addButtonRef }: {
  issue: Issue
  compact?: boolean
  autoTaggingConfigured?: boolean
  onAdd?: () => void
  addButtonRef?: Ref<HTMLButtonElement>
}) {
  const manual = [...new Set(manualIssueTags(issue))]
  const automatic = [...new Set(issue.automaticTags ?? issue.tags?.filter((tag) => !manual.includes(tag)))]
  const empty = !manual.length && !automatic.length

  if (compact) return empty ? null : (
    <ul aria-label={t(Copy.Issues.Tags)} className="my-0.5 flex min-w-0 max-w-full flex-wrap gap-1">
      <TagChips tags={manual} />
      <TagChips tags={automatic.filter((tag) => !manual.includes(tag))} automatic />
    </ul>
  )

  return (
    <section aria-label={t(Copy.Issues.Tags)} className="min-w-0">
      <div className="mb-1.5 flex items-center justify-between gap-2">
        <h3 className="font-semibold">{t(Copy.Issues.Tags)}</h3>
        <button type="button" ref={addButtonRef} onClick={onAdd}
          className="inline-flex min-h-8 shrink-0 items-center gap-1 rounded-md px-2 text-sm font-medium text-accent hover:bg-wash">
          <Plus size={14} aria-hidden />{" " + t(Copy.Issues.AddTag)}</button>
      </div>
      {empty ? <p className="text-sm text-muted">{t(Copy.Issues.NoTags)}{autoTaggingConfigured && ' Auto-tagging runs when the title or description changes.'}
      </p> : <div className="flex flex-wrap gap-x-4 gap-y-2">
        {manual.length > 0 && <div className="grid min-w-0 gap-1">
          <span className="text-xs text-muted">{t(Copy.Issues.Manual)}</span>
          <ul aria-label={t(Copy.Issues.ManualTags)} className="flex min-w-0 flex-wrap gap-1"><TagChips tags={manual} /></ul>
        </div>}
        {automatic.length > 0 && <div className="grid min-w-0 gap-1">
          <span className="text-xs text-muted">{t(Copy.Issues.Automatic)}</span>
          <ul aria-label={t(Copy.Issues.AutomaticTags)} className="flex min-w-0 flex-wrap gap-1"><TagChips tags={automatic} automatic /></ul>
        </div>}
      </div>}
    </section>
  )
}
