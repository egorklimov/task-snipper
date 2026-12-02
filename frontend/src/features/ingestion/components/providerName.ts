import type { IngestionProvider } from '../../../api/client'

const providerNames: Record<IngestionProvider, string> = { jira: 'Jira', youtrack: 'YouTrack' }

export function providerName(provider: IngestionProvider) {
  return providerNames[provider]
}
