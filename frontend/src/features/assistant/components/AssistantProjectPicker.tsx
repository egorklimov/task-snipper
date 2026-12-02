import { Copy, t } from '../../../i18n'
import { Check, Folder, Layers3, Search } from 'lucide-react'
import { useState } from 'react'
import type { AssistantSessionTurn } from '../../../api/client'
import { fieldControl } from '../../../shared/ui/ui'

export type ProjectOption = Extract<AssistantSessionTurn['blocks'][number], { type: 'project_choices' }>['options'][number]

export function AssistantProjectPicker({ options, label, selectedId, onSelect, onClear, autoFocus = false, disabled = false }: {
  options: readonly ProjectOption[]
  label: string
  selectedId?: ProjectOption['projectId']
  onSelect: (option: ProjectOption) => void
  onClear?: () => void
  autoFocus?: boolean
  disabled?: boolean
}) {
  const [search, setSearch] = useState('')
  const term = search.trim().toLowerCase()
  const showSearch = autoFocus || options.length > 5
  const matches = term
    ? options.filter(({ title, projectId }) => title.toLowerCase().includes(term) || String(projectId) === term)
    : options
  const titles = new Map<string, number>()
  for (const { title } of options) titles.set(title, (titles.get(title) ?? 0) + 1)

  const row = 'flex min-h-10 w-full min-w-0 items-center gap-2 rounded-md px-2 py-1.5 text-left text-sm hover:bg-wash focus-visible:-outline-offset-2 aria-pressed:bg-selected aria-pressed:font-medium disabled:opacity-60'

  return (
    <div role="group" aria-label={label} className="grid min-w-0 gap-1">
      {showSearch && <label className="relative block min-w-0">
        <Search className="pointer-events-none absolute top-1/2 left-2.5 -translate-y-1/2 text-muted" size={15} aria-hidden />
        <input type="search" aria-label={t(Copy.Assistant.FindAProject)} placeholder={t(Copy.Assistant.FindAProject)} autoFocus={autoFocus}
          className={fieldControl + ' pl-8'} value={search} disabled={disabled}
          onChange={(event) => setSearch(event.currentTarget.value)} />
      </label>}
      <ul className="grid max-h-40 min-w-0 gap-0.5 overflow-y-auto overscroll-contain px-px py-1">
        {onClear && !term && <li>
          <button type="button" className={row} aria-pressed={selectedId === undefined} disabled={disabled} onClick={onClear}>
            <Layers3 size={15} className="shrink-0 text-muted" aria-hidden />
            <span className="min-w-0 flex-1">{t(Copy.Assistant.AllProjects)}</span>
            {selectedId === undefined && <Check size={15} className="shrink-0 text-accent" aria-hidden />}
          </button>
        </li>}
        {matches.map((option) => (
          <li key={option.projectId} className="min-w-0">
            <button type="button" className={row} aria-pressed={selectedId === option.projectId} disabled={disabled}
              onClick={() => onSelect(option)}>
              <Folder size={15} className="shrink-0 text-muted" aria-hidden />
              <span className="min-w-0 flex-1 wrap-anywhere">{option.title}</span>
              {(titles.get(option.title) ?? 0) > 1 && <span className="shrink-0 text-xs text-muted">#{option.projectId}</span>}
              {selectedId === option.projectId && <Check size={15} className="shrink-0 text-accent" aria-hidden />}
            </button>
          </li>
        ))}
      </ul>
      {matches.length === 0 && <p className="px-2 pb-2 text-sm text-muted" role="status">
        {term ? t(Copy.Assistant.NoMatchingProjects) : t(Copy.Assistant.NoProjectsAvailable)}
      </p>}
    </div>
  )
}
