import { Copy, t } from '../../i18n'
import { RefreshCw } from 'lucide-react'
import { iconButton, secondaryButton } from './controls'

export function RefreshButton({ label, refreshing, onClick }: { label: string; refreshing: boolean; onClick: () => void }) {
  return <button type="button" className={iconButton} aria-label={label} title={label}
    disabled={refreshing} onClick={onClick}><RefreshCw size={15} aria-hidden className={refreshing ? 'motion-safe:animate-spin' : ''} /></button>
}

export function PageNavigation({ label, page, hasNext, onPage }: {
  label: string
  page: number
  hasNext: boolean
  onPage: (page: number) => void
}) {
  if (page === 1 && !hasNext) return null

  return (
    <nav aria-label={label} className="flex items-center justify-between gap-2 border-t border-line px-3 py-2">
      <button type="button" className={secondaryButton} disabled={page === 1} onClick={() => onPage(page - 1)}>{t(Copy.Common.Previous)}</button>
      <span className="text-sm text-muted tabular-nums" aria-live="polite">{t(Copy.Common.Page) + " "}{page}</span>
      <button type="button" className={secondaryButton} disabled={!hasNext} onClick={() => onPage(page + 1)}>{t(Copy.Common.Next)}</button>
    </nav>
  )
}
