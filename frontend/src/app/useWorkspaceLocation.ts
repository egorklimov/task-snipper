import { useEffect, useState } from 'react'
import { analyticsHref, readAnalyticsLocation } from '../features/analytics/analyticsLocation'
import { issueHref, projectHref, readProjectLocation } from '../shared/routing/workspaceLocation'

export function useWorkspaceLocation() {
  const [hash, setHash] = useState(() => window.location.hash)

  useEffect(() => {
    const syncLocation = () => {
      const current = window.location.hash
      const project = readProjectLocation(current)
      const analytics = readAnalyticsLocation(current)
      const canonical = project
        ? project.projectId !== undefined && project.issueShortId !== undefined
          ? issueHref(project.organizationId, project.projectId, project.issueShortId)
          : projectHref(project.organizationId, project.projectId)
        : analytics ? analyticsHref(analytics.organizationId, analytics.view) : current
      if (canonical !== current) window.history.replaceState(null, '', canonical)
      setHash(canonical)
    }
    syncLocation()
    window.addEventListener('hashchange', syncLocation)
    window.addEventListener('popstate', syncLocation)
    return () => {
      window.removeEventListener('hashchange', syncLocation)
      window.removeEventListener('popstate', syncLocation)
    }
  }, [])

  function navigate(hash: string, replace = false) {
    if (window.location.hash !== hash) {
      const href = hash || window.location.pathname + window.location.search
      if (replace) window.history.replaceState(null, '', href)
      else window.history.pushState(null, '', href)
    }
    setHash(hash)
  }

  return { hash, navigate }
}
