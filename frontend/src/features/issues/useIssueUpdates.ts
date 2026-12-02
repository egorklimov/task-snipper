import { useQueryClient } from '@tanstack/react-query'
import { useEffect } from 'react'
import type { TaskSnipperApi } from '../../api/client'

export function useIssueUpdates(api: TaskSnipperApi, scope: string, organizationId: number | undefined) {
  const queryClient = useQueryClient()

  useEffect(() => {
    if (organizationId === undefined || !api.subscribeToIssueChanges) return

    let subscribed = true
    const unsubscribe = api.subscribeToIssueChanges(organizationId, (message) => {
      const keys = message.eventType === 'ready'
        ? [[scope, 'issues'], [scope, 'issue']]
        : [[scope, 'issues', message.projectId], [scope, 'issue', message.issueId]]

      for (const queryKey of keys) {
        // Restart reads that may have taken a snapshot before the stream signaled a change.
        void queryClient.cancelQueries({ queryKey }).then(() => {
          if (subscribed) return queryClient.invalidateQueries({ queryKey })
        })
      }
    })

    return () => {
      subscribed = false
      unsubscribe()
    }
  }, [api, organizationId, queryClient, scope])
}
