
export function splitEntries(value: string) {
  return [...new Set(value.split(',').map((entry) => entry.trim()).filter(Boolean))]
}

export function taskCount(count: number) {
  return `${count} ${count === 1 ? 'task' : 'tasks'}`
}
