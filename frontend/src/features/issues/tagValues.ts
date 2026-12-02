import type { Issue } from '../../api/client'

export type TagDraft = { tags: string[]; input: string }

export function tagValues({ tags, input }: TagDraft): string[] {
  const tag = input.trim()
  return tag && !tags.includes(tag) ? [...tags, tag] : tags
}

export function sameTags(left: string[], right: string[]): boolean {
  return left.length === right.length && left.every((tag, index) => tag === right[index])
}

export function manualIssueTags(issue: Pick<Issue, 'manualTags' | 'automaticTags' | 'tags'>): string[] {
  if (issue.manualTags) return issue.manualTags
  const automatic = new Set(issue.automaticTags)
  return issue.tags?.filter((tag) => !automatic.has(tag)) ?? []
}
