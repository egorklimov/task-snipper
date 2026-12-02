import { Copy, t } from '../../i18n'
import { AlertCircle } from 'lucide-react'
import type { ReactNode } from 'react'

export function EmptyState({ title, description, action, heading: Heading = 'h2' }: {
  title: string
  description: string
  action?: ReactNode
  heading?: 'h1' | 'h2'
}) {
  return (
    <section className="px-5 py-7 sm:px-7 sm:py-9">
      <div className="max-w-[52ch]">
        <Heading className="text-xl font-semibold tracking-tight">{title}</Heading>
        <p className="mt-1.5 text-muted">{description}</p>
      </div>
      {action && <div className="mt-4 flex flex-wrap items-center gap-2">{action}</div>}
    </section>
  )
}

export function ErrorState({ error, retry }: { error: unknown; retry?: () => void }) {
  const message = error instanceof Error ? error.message : 'Try again.'
  return (
    <div className="my-3 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-900" role="alert">
      <AlertCircle className="mt-0.5 shrink-0" size={16} aria-hidden />
      <div className="min-w-0 wrap-anywhere">
        <p className="font-semibold">{t(Copy.Common.RequestFailed)}</p>
        <p>{message}</p>
        {retry && <button type="button" className="mt-1 font-medium underline underline-offset-2" onClick={retry}>{t(Copy.Common.Retry)}</button>}
      </div>
    </div>
  )
}

export function LoadingRows({ count = 4 }: { count?: number }) {
  return (
    <div role="status" aria-label={t(Copy.Common.Loading)} className="grid gap-2 py-3">
      {Array.from({ length: count }, (_, index) => <div key={index} className="h-8 rounded-md bg-wash motion-safe:animate-pulse" aria-hidden />)}
    </div>
  )
}
