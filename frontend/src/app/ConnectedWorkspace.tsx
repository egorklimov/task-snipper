import { Copy, t } from '../i18n'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useId, useMemo, useState } from 'react'
import { ApiError, createRestApi } from '../api/client'
import type { CurrentAccount, TaskSnipperApi } from '../api/client'
import { createMockApi } from '../api/mock'
import { readAnalyticsLocation } from '../features/analytics/analyticsLocation'
import { SessionFrame, SessionScreen } from '../features/auth/components/SessionScreen'
import { invitationRoute, readInvitationRoute } from '../features/auth/invitationLocation'
import { ErrorState, LoadingRows, secondaryButton } from '../shared/ui/ui'
import { Workspace } from './Workspace'
import { projectHref, readAssistantLocation, readProjectLocation, readSettingsLocation } from '../shared/routing/workspaceLocation'
import type { Connection } from './connection'

let demoApi: TaskSnipperApi | undefined

function organizationFromLocation(hash: string) {
  return readProjectLocation(hash)?.organizationId ?? readSettingsLocation(hash)?.organizationId
    ?? readAnalyticsLocation(hash)?.organizationId ?? readAssistantLocation(hash)?.organizationId
}

export function ConnectedWorkspace({ connection, openSettings }: { connection: Connection; openSettings: () => void }) {
  const client = useQueryClient()
  const connectionId = useId()
  const accountKey = useMemo(() => [connectionId, 'account'], [connectionId])
  const [invitation, setInvitation] = useState(() => readInvitationRoute(window.location.hash))
  const [organizationLink, setOrganizationLink] = useState(() => organizationFromLocation(window.location.hash) !== undefined)
  const api = useMemo(() => connection.mode === 'mock' ? (demoApi ??= createMockApi()) :
    createRestApi(connection.baseUrl, () => {
      if (client.getQueryData<CurrentAccount | null>(accountKey)) {
        void client.invalidateQueries({ queryKey: accountKey }, { cancelRefetch: false })
      }
    }), [accountKey, client, connection])
  const auth = api.auth

  const account = useQuery({
    queryKey: accountKey,
    enabled: Boolean(auth),
    queryFn: ({ signal }) => auth!.currentAccount(signal),
  })
  const signOut = useMutation({
    mutationFn: () => auth!.signOut(),
    onSuccess: async () => {
      await client.cancelQueries({ queryKey: accountKey })
      client.setQueryData(accountKey, null)
    },
  })

  useEffect(() => {
    function syncInvitation() {
      const hash = window.location.hash
      const token = readInvitationRoute(hash)
      setOrganizationLink(organizationFromLocation(hash) !== undefined)
      if (token) window.history.replaceState(null, '', invitationRoute)
      setInvitation((previous) => token === '' && previous !== null ? previous : token)
    }
    syncInvitation()
    window.addEventListener('hashchange', syncInvitation)
    return () => window.removeEventListener('hashchange', syncInvitation)
  }, [])

  async function refreshAccount() {
    await client.cancelQueries({ queryKey: accountKey })
    const current = await auth!.currentAccount()
    if (!current) throw new ApiError(401, 'The browser blocked the session cookie.')
    return current
  }

  if (!auth) return <WorkspaceMount api={api} source="mock" mode="mock" openSettings={openSettings} />

  if (account.isPending || account.data === undefined || !account.data || invitation !== null) {
    return (
      <SessionFrame openSettings={openSettings}>
        {account.isPending ? <LoadingRows count={2} />
          : account.data === undefined ? <ErrorState error={account.error} retry={() => void account.refetch()} />
          : <SessionScreen key={invitation} auth={auth} account={account.data} invitation={invitation} endpoint={connection.baseUrl}
            organizationLink={organizationLink} onSignedIn={async (pendingToken) => {
              const current = await refreshAccount()
              if (pendingToken && invitation === null) {
                window.history.replaceState(null, '', invitationRoute)
                setInvitation(pendingToken)
              }
              client.setQueryData(accountKey, current)
            }} onAccepted={async ({ organizationId }) => {
              const current = await refreshAccount()
              window.location.hash = projectHref(organizationId)
              setInvitation(null)
              client.setQueryData(accountKey, current)
            }} />}
      </SessionFrame>
    )
  }

  const membershipKey = JSON.stringify(account.data.memberships.map(({ organizationId, roles }) => [organizationId, [...roles].sort()]))
  const source = new URL(connection.baseUrl, window.location.origin).href.replace(/\/+$/, '') + '#account-' + account.data.accountId

  return (
    <WorkspaceMount key={account.data.accountId + ':' + membershipKey} api={api} source={source} mode="api"
      account={account.data} onAccessChanged={() => void client.invalidateQueries({ queryKey: accountKey })} openSettings={openSettings}
      sessionActions={<>
        <button type="button" className={secondaryButton + ' whitespace-nowrap'} disabled={signOut.isPending} onClick={() => signOut.mutate()}>
          {signOut.isPending ? t(Copy.Workspace.SigningOut) : t(Copy.Workspace.SignOut)}
        </button>
        {signOut.isError && <p role="alert" className="max-w-40 text-xs text-red-800 wrap-anywhere">{signOut.error.message}</p>}
      </>} />
  )
}

function WorkspaceMount(props: Omit<Parameters<typeof Workspace>[0], 'scope'>) {
  const scope = useId()
  const client = useQueryClient()

  useEffect(() => () => {
    const filter = { queryKey: [scope] }
    void client.cancelQueries(filter)
    client.removeQueries(filter)
  }, [scope, client])

  return <Workspace {...props} scope={scope} />
}
