import type { ReportSummary } from '../../../api/client'

const statusLabel: Record<ReportSummary['status'], string> = { queued: 'Queued', running: 'Running', succeeded: 'Ready', failed: 'Failed' }

const statusColor: Record<ReportSummary['status'], string> = {
  queued: 'text-muted', running: 'text-accent', succeeded: 'text-success', failed: 'text-red-800',
}

export function ReportStatus({ status, live = false }: { status: ReportSummary['status']; live?: boolean }) {
  return <span role={live ? 'status' : undefined} className={'inline-flex items-center gap-1.5 ' + statusColor[status]}>
    <span className="size-1.5 shrink-0 rounded-full bg-current" aria-hidden />{statusLabel[status]}
  </span>
}
