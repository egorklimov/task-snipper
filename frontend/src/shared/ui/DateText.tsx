
const shortDate = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short' })

const fullDate = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short' })

export function DateText({ iso, full = false }: { iso: string; full?: boolean }) {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return <span>{iso || '—'}</span>
  return <time dateTime={iso} title={fullDate.format(date)}>{(full ? fullDate : shortDate).format(date)}</time>
}
