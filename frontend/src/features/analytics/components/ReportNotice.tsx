import { Copy, t } from '../../../i18n'
import { Check, X } from 'lucide-react'
import type { ReportSummary } from '../../../api/client'
import { iconButton, secondaryButton } from '../../../shared/ui/ui'
import { reportTypeLabel } from '../analyticsReports'

export function ReportNotice({ report, inline, onOpen, onDismiss }: {
  report: ReportSummary | undefined | null
  inline: boolean
  onOpen: (id: number) => void
  onDismiss: (id: number) => void
}) {
  return (
    <div className={report ? 'report-notice' + (inline ? ' report-notice-inline' : '') : 'sr-only'}>
      <div role="status" className="min-w-0">
        {report && <>
          <p className="flex items-start gap-1.5 font-semibold">
            <Check size={15} className="mt-0.5 shrink-0 text-success" aria-hidden />{" " + t(Copy.Analytics.ReportReady)}</p>
          <p className="mt-0.5 text-xs text-muted wrap-anywhere">{reportTypeLabel[report.reportType]} #{report.reportId}</p>
        </>}
      </div>
      {report && <>
        <button type="button" className={secondaryButton} onClick={() => onOpen(report.reportId)}>{t(Copy.Analytics.OpenReport)}</button>
        <button type="button" className={iconButton} aria-label={t(Copy.Analytics.DismissReportNotification)} onClick={() => onDismiss(report.reportId)}>
          <X size={16} aria-hidden />
        </button>
      </>}
    </div>
  )
}
