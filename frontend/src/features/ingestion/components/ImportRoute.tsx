import { ArrowDown, ArrowRight, Database, PanelTop } from 'lucide-react'
import type { ReactNode } from 'react'
import type { IngestionProvider } from '../../../api/client'
import { Copy, t } from '../../../i18n'

import { providerName } from './providerName'

export function ImportRoute({ provider, source, destination }: {
  provider: IngestionProvider
  source: ReactNode
  destination: ReactNode
}) {
  return (
    <section aria-label={t(Copy.Ingestion.ImportRoute)} className="grid items-start gap-y-2 sm:grid-cols-[minmax(0,1fr)_2.75rem_minmax(0,1fr)]">
      <div className="min-w-0 border border-line bg-surface">
        <h2 className="flex items-center gap-2 border-b border-line bg-detail px-4 py-2.5 text-sm font-semibold">
          <Database size={16} strokeWidth={1.5} className="shrink-0 text-accent" aria-hidden />
          {t(Copy.Ingestion.FromProvider, { provider: providerName(provider) })}
        </h2>
        <div className="grid gap-4 p-4">{source}</div>
      </div>
      <div className="flex min-h-8 items-center justify-center text-accent sm:mt-8" aria-hidden>
        <ArrowDown size={20} strokeWidth={1.5} className="sm:hidden" />
        <ArrowRight size={22} strokeWidth={1.5} className="hidden sm:block" />
      </div>
      <div className="min-w-0 border border-line bg-surface">
        <h2 className="flex items-center gap-2 border-b border-line bg-selected px-4 py-2.5 text-sm font-semibold">
          <PanelTop size={16} strokeWidth={1.5} className="shrink-0 text-accent" aria-hidden />
          {t(Copy.Ingestion.ToTasksnipper)}
        </h2>
        <div className="grid gap-4 p-4">{destination}</div>
      </div>
    </section>
  )
}
