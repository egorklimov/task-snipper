import { Copy, t } from '../../i18n'
import { useMutation } from '@tanstack/react-query'
import { X } from 'lucide-react'
import { useEffect, useId, useRef } from 'react'
import type { ReactNode } from 'react'
import { iconButton, secondaryButton } from './controls'
import { ErrorState } from './Feedback'

export function Modal({ open, title, onClose, children }: {
  open: boolean
  title: string
  onClose: () => void
  children: ReactNode
}) {
  const ref = useRef<HTMLDialogElement>(null)
  const titleId = useId()

  useEffect(() => {
    const dialog = ref.current
    if (open && dialog && !dialog.open) dialog.showModal()
    if (!open && dialog?.open) dialog.close()
  }, [open])

  return (
    <dialog ref={ref} aria-labelledby={titleId}
      onCancel={(event) => { event.preventDefault(); onClose() }}
      className="overlay m-auto max-h-[calc(100dvh-2rem)] w-[min(29rem,calc(100%-2rem))] overflow-auto rounded-md border border-line text-ink">
      <header className="flex items-center justify-between gap-3 border-b border-line bg-detail px-5 py-2.5">
        <h2 id={titleId} className="text-lg font-[650] tracking-tight">{title}</h2>
        <button type="button" className={iconButton} onClick={onClose} aria-label={`Close ${title.toLowerCase()}`}><X size={17} aria-hidden /></button>
      </header>
      {open && <div className="px-5 pt-4 pb-5">{children}</div>}
    </dialog>
  )
}

export function ConfirmDelete({ kind, name, description, onClose, remove, onDeleted }: {
  kind: 'organization' | 'project' | 'task'
  name: string
  description: string
  onClose: () => void
  remove: () => Promise<void>
  onDeleted: () => void | Promise<void>
}) {
  const mutation = useMutation({ mutationFn: remove, onSuccess: onDeleted })
  const close = () => { if (!mutation.isPending) onClose() }

  return (
    <Modal open title={`Delete ${kind}?`} onClose={close}>
      <p className="wrap-anywhere"><strong>{name}</strong>. {description}</p>
      {mutation.isError && <ErrorState error={mutation.error} />}
      <div className="mt-5 flex flex-wrap justify-end gap-2">
        <button type="button" className={secondaryButton} onClick={close} disabled={mutation.isPending}>{t(Copy.Common.Cancel)}</button>
        <button type="button" className="min-h-9 rounded-lg bg-red-800 px-3 py-1.5 font-semibold text-white hover:bg-red-900 disabled:opacity-50"
          disabled={mutation.isPending} onClick={() => mutation.mutate()}>
          {mutation.isPending ? t(Copy.Common.Deleting) : `Delete ${kind}`}
        </button>
      </div>
    </Modal>
  )
}
