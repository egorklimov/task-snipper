const statusLabels = new Map([
  ['open', 'Open'], ['in_progress', 'In progress'], ['in_review', 'In review'], ['done', 'Done'], ['closed', 'Closed'],
])

export function statusText(status: string) {
  return statusLabels.get(status) ?? (status || 'No status')
}
