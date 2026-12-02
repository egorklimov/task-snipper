import type { AssistantSession, Organization } from '../../../api/client'
import { assistantHref } from '../../../shared/routing/workspaceLocation'

const dateLabel = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short' })
const pastDateLabel = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })

function historyDay(session: AssistantSession) {
  const lastActivity = new Date(session.updatedAt)
  const date = Number.isNaN(lastActivity.getTime()) ? new Date(session.createdAt) : lastActivity
  date.setHours(0, 0, 0, 0)
  return Number.isNaN(date.getTime()) ? null : date.getTime()
}

export function AssistantHistory({ sessions, organizationId, currentSessionId }: {
  sessions: AssistantSession[]
  organizationId: Organization['id']
  currentSessionId?: AssistantSession['sessionId']
}) {
  const today = new Date()
  today.setHours(0, 0, 0, 0)
  const yesterday = new Date(today)
  yesterday.setDate(yesterday.getDate() - 1)

  const byDay = new Map<number | null, AssistantSession[]>()
  for (const session of sessions) {
    const day = historyDay(session)
    const group = byDay.get(day)
    if (group) group.push(session)
    else byDay.set(day, [session])
  }
  const groups = [...byDay].sort(([first], [second]) =>
    (second ?? Number.NEGATIVE_INFINITY) - (first ?? Number.NEGATIVE_INFINITY))

  function heading(day: number | null) {
    if (day === null) return 'Unknown date'
    if (day === today.getTime()) return 'Today'
    if (day === yesterday.getTime()) return 'Yesterday'
    return (new Date(day).getFullYear() === today.getFullYear() ? dateLabel : pastDateLabel).format(day)
  }

  return (
    <ul className="grid max-h-36 min-h-0 min-w-0 grid-cols-[minmax(0,1fr)] gap-2 overflow-x-hidden overflow-y-auto [scrollbar-width:thin] md:max-h-none">
      {groups.map(([day, items]) => <li key={day ?? 'unknown'} className="min-w-0">
        <h3 className="px-2 pt-1.5 pb-0.5 text-xs font-medium text-muted">{heading(day)}</h3>
        <ul className="grid grid-cols-[minmax(0,1fr)] gap-0.5">
          {items.map((item) => <li key={item.sessionId} className="min-w-0">
            <a href={assistantHref(organizationId, item.sessionId)} aria-current={item.sessionId === currentSessionId ? 'page' : undefined}
              className="block min-h-9 rounded-md px-2 py-2 text-sm hover:bg-wash focus-visible:-outline-offset-2 aria-[current=page]:bg-selected">
              <span className="block truncate" title={item.title || undefined}>{item.title || 'New chat'}</span>
            </a>
          </li>)}
        </ul>
      </li>)}
    </ul>
  )
}
