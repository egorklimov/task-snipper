import { Copy, t } from '../../../i18n'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Copy as CopyIcon, MailPlus } from 'lucide-react'
import { useState } from 'react'
import type { FormEvent } from 'react'
import type { IssuedInvitation, Organization, WorkspaceAuth } from '../../../api/client'
import { invitationRoute } from '../../auth/invitationLocation'
import { DateText, ErrorState, LoadingRows, fieldControl, primaryButton, secondaryButton, textButton } from '../../../shared/ui/ui'

export function OrganizationInvitations({ auth, scope, organizationId }: {
  auth: WorkspaceAuth
  scope: string
  organizationId: Organization['id']
}) {
  const client = useQueryClient()
  const key = [scope, 'invitations', organizationId]
  const [issued, setIssued] = useState<IssuedInvitation>()
  const [copied, setCopied] = useState(false)
  const list = useQuery({ queryKey: key, queryFn: ({ signal }) => auth.listInvitations(organizationId, signal) })
  const create = useMutation({
    mutationFn: (body: Parameters<WorkspaceAuth['createInvitation']>[1]) => auth.createInvitation(organizationId, body),
    gcTime: 0,
    onSuccess: (invitation) => {
      setIssued(invitation)
      setCopied(false)
      void client.invalidateQueries({ queryKey: key })
    },
  })
  const revoke = useMutation({
    mutationFn: (id: IssuedInvitation['invitation']['id']) => auth.revokeInvitation(organizationId, id),
    onSuccess: (_, id) => {
      if (issued?.invitation.id === id) {
        setIssued(undefined)
        create.reset()
      }
      void client.invalidateQueries({ queryKey: key })
    },
  })

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (create.isPending) return
    const values = new FormData(event.currentTarget)
    const email = String(values.get('email') ?? '').trim()
    const target = String(values.get('targetUserId') ?? '').trim()
    const role = values.get('role') === 'admin' ? 'admin' : 'member'
    create.mutate({ email, role, ...(target && { targetUserId: Number(target) }) })
  }

  const link = issued
    ? new URL(invitationRoute + '?' + new URLSearchParams({ token: issued.token }), window.location.href).href : undefined

  return (
    <section aria-label={t(Copy.Workspace.Invitations)} className="mt-7 border-t border-line pt-5">
      <h2 className="mb-4 text-xl font-semibold">{t(Copy.Workspace.Invitations)}</h2>
      <form className="grid gap-3 sm:grid-cols-2" onSubmit={submit}>
        <label className="grid gap-1.5 font-medium">{t(Copy.Workspace.InviteEmail)}<input name="email" type="email" className={fieldControl} autoComplete="email" required disabled={create.isPending} />
        </label>
        <label className="grid gap-1.5 font-medium">{t(Copy.Workspace.Role)}<select name="role" className={fieldControl} defaultValue="member" disabled={create.isPending}>
            <option value="member">{t(Copy.Workspace.Member)}</option><option value="admin">{t(Copy.Workspace.Admin)}</option>
          </select>
        </label>
        <label className="grid gap-1.5 font-medium">{t(Copy.Workspace.ExistingUserId) + " "}<span className="sr-only">{t(Copy.Workspace.Optional)}</span>
          <input name="targetUserId" type="number" min={1} max={Number.MAX_SAFE_INTEGER} step={1} className={fieldControl}
            placeholder={t(Copy.Workspace.Optional2)} disabled={create.isPending} />
        </label>
        <button type="submit" className={primaryButton + ' self-end justify-self-start'} disabled={create.isPending}>
          <MailPlus size={16} aria-hidden /> {create.isPending ? t(Copy.Workspace.Creating) : t(Copy.Workspace.CreateInvitation)}
        </button>
      </form>
      {create.isError && <ErrorState error={create.error} />}
      {link && <div className="mt-4 grid min-w-0 gap-2 rounded-lg border border-line bg-detail p-3">
        <label className="grid min-w-0 gap-1.5 font-medium">{t(Copy.Workspace.InvitationLink)}<input className={fieldControl} readOnly value={link} onFocus={(event) => event.currentTarget.select()} />
        </label>
        <div className="flex items-center gap-3">
          <button type="button" className={secondaryButton} onClick={async () => {
            try { await navigator.clipboard.writeText(link); setCopied(true) } catch { setCopied(false) }
          }}><CopyIcon size={15} aria-hidden />{" " + t(Copy.Workspace.CopyLink)}</button>
          {copied && <span role="status" className="text-sm text-accent">{t(Copy.Workspace.Copied)}</span>}
        </div>
      </div>}
      {list.isPending && <LoadingRows count={2} />}
      {list.isError && <ErrorState error={list.error} retry={() => void list.refetch()} />}
      {revoke.isError && <ErrorState error={revoke.error} />}
      {list.data?.length === 0 && <p className="mt-4 text-sm text-muted">{t(Copy.Workspace.NoPendingInvitations)}</p>}
      {Boolean(list.data?.length) && <ul aria-label={t(Copy.Workspace.PendingInvitations)} className="mt-4 divide-y divide-line border-t border-line">
        {list.data?.map((invitation) => <li key={invitation.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
          <div className="min-w-0">
            <p className="font-medium wrap-anywhere">{invitation.email}</p>
            <p className="text-sm text-muted">{invitation.role}{" " + t(Copy.Workspace.Expires) + " "}<DateText iso={invitation.expiresAt} full /></p>
          </div>
          <button type="button" className={textButton + ' min-h-9'} disabled={revoke.isPending}
            aria-label={'Revoke invitation for ' + invitation.email} onClick={() => revoke.mutate(invitation.id)}>{t(Copy.Workspace.Revoke)}</button>
        </li>)}
      </ul>}
    </section>
  )
}
