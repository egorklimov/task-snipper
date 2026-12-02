import { statusText } from './statusText'
import { CheckCircle2, Circle, CircleDashed, CircleDot } from 'lucide-react'

function statusStyle(status: string) {
  switch (status.trim().toLowerCase()) {
    case 'in progress':
    case 'in_progress':
    case 'в работе':
      return { icon: CircleDot, color: 'text-accent' }
    case 'in review':
    case 'in_review':
    case 'на проверке':
      return { icon: CircleDashed, color: 'text-warning' }
    case 'done':
    case 'closed':
    case 'готово':
      return { icon: CheckCircle2, color: 'text-success' }
    default:
      return { icon: Circle, color: 'text-muted' }
  }
}

export function StatusLabel({ status }: { status: string }) {
  const { icon: Icon, color } = statusStyle(status)
  return <span className={`inline-flex max-w-full items-center gap-1.5 text-xs font-medium wrap-anywhere ${color}`}>
    <Icon size={14} className="shrink-0" aria-hidden /><span className="min-w-0">{statusText(status)}</span>
  </span>
}
