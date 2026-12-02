import { Copy, t } from '../../../i18n'
import { X } from 'lucide-react'
import { useId, useRef } from 'react'
import { tagTone } from '../tagTone'
import { tagValues } from '../tagValues'
import type { TagDraft } from '../tagValues'
import { fieldControl, secondaryButton } from '../../../shared/ui/ui'

export function TagField({ label, value, onChange, hint, autoFocus = false }: {
  label: string
  value: TagDraft
  onChange: (value: TagDraft) => void
  hint?: string
  autoFocus?: boolean
}) {
  const id = useId()
  const input = useRef<HTMLInputElement>(null)
  const next = tagValues(value)

  function addTag() {
    onChange({ tags: next, input: '' })
    input.current?.focus()
  }

  return (
    <div className="grid min-w-0 gap-1.5">
      <label htmlFor={id} className="font-medium">{label}</label>
      {hint && <p id={id + '-hint'} className="text-sm text-muted">{hint}</p>}
      <div className="flex items-center gap-2">
        <input ref={input} id={id} className={fieldControl} value={value.input} placeholder={t(Copy.Issues.AddATag)}
          autoComplete="off" autoFocus={autoFocus} aria-describedby={hint ? id + '-hint' : undefined}
          onChange={(event) => onChange({ ...value, input: event.currentTarget.value })}
          onKeyDown={(event) => {
            if (event.key === 'Enter' && !event.nativeEvent.isComposing && value.input.trim()) {
              event.preventDefault()
              addTag()
            }
          }} />
        <button type="button" className={secondaryButton} disabled={next === value.tags} onClick={addTag}>{t(Copy.Issues.Add)}</button>
      </div>
      {value.tags.length > 0 && <ul aria-label={label + ' added'} className="flex flex-wrap gap-1.5">
        {value.tags.map((tag, index) => <li key={index + ':' + tag} className={'inline-flex max-w-full items-center gap-1.5 rounded-full border pl-2.5 text-sm font-medium ' + tagTone(tag)}>
          <span aria-hidden className="size-1.5 shrink-0 rounded-full bg-current" />
          <span className="min-w-0 wrap-anywhere">{tag}</span>
          <button type="button" aria-label={'Remove ' + tag} className="inline-flex size-7 shrink-0 items-center justify-center rounded-full hover:bg-surface/60"
            onClick={() => {
              onChange({ ...value, tags: value.tags.filter((_, position) => position !== index) })
              input.current?.focus()
            }}>
            <X size={14} aria-hidden />
          </button>
        </li>)}
      </ul>}
    </div>
  )
}
