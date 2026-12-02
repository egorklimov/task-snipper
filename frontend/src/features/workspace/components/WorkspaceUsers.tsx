import { Copy, t } from '../../../i18n'
import { useMutation } from '@tanstack/react-query'
import { Plus } from 'lucide-react'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError } from '../../../api/client'
import type { Organization, TaskSnipperApi, User, UserCreate } from '../../../api/client'
import { EmptyState, ErrorState, Modal, fieldControl, primaryButton, secondaryButton, splitEntries, useIdempotentCreate } from '../../../shared/ui/ui'

export function UsersPanel({ api, organization, canRevoke, onAccessChanged }: {
  api: TaskSnipperApi
  organization: Organization
  canRevoke: boolean
  onAccessChanged?: () => void
}) {
  const [email, setEmail] = useState('')
  const [creating, setCreating] = useState(false)
  const [created, setCreated] = useState<User>()
  const [revokeTarget, setRevokeTarget] = useState<User>()
  const revoke = useMutation({
    mutationFn: (id: User['id']) => api.auth!.revokeMembership(organization.id, id),
    onSuccess: () => {
      setRevokeTarget(undefined)
      onAccessChanged?.()
    },
  })
  const lookup = useMutation({ mutationFn: (value: string) => api.findUserByEmail(organization.id, value) })
  const notFound = lookup.error instanceof ApiError && lookup.error.status === 404
  const user = lookup.data ?? created

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!email.trim() || lookup.isPending) return
    setCreated(undefined)
    lookup.mutate(email.trim())
  }

  return (
    <section>
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-xl font-semibold">{t(Copy.Workspace.Users)}</h2>
        {(user || (lookup.isError && !notFound)) && <button type="button" className={secondaryButton} onClick={() => setCreating(true)}>
          <Plus size={16} aria-hidden />{" " + t(Copy.Workspace.NewUser)}</button>}
      </div>
      <form className="flex max-w-lg flex-wrap items-end gap-2" onSubmit={submit}>
        <label className="grid min-w-44 flex-1 gap-1.5 font-medium">{t(Copy.Workspace.FindByEmail)}<input type="email" className={fieldControl} value={email} required placeholder={t(Copy.Workspace.NameExampleCom)}
            onChange={(event) => { setEmail(event.currentTarget.value); lookup.reset(); setCreated(undefined) }} disabled={lookup.isPending} />
        </label>
        <button type="submit" className={secondaryButton} disabled={!email.trim() || lookup.isPending}>{lookup.isPending ? t(Copy.Workspace.Finding) : t(Copy.Workspace.FindUser)}</button>
      </form>

      <div className="mt-5">
        {notFound ? <EmptyState title={t(Copy.Workspace.NoUserFound)} description={`There is no account for ${lookup.variables} in this organization.`}
          action={<button type="button" className={primaryButton} onClick={() => setCreating(true)}>{t(Copy.Workspace.CreateUser)}</button>} />
          : lookup.isError ? <ErrorState error={lookup.error} retry={() => { if (lookup.variables) lookup.mutate(lookup.variables) }} />
            : user ? <UserDetails user={user} created={Boolean(created)}
              onRevoke={canRevoke && api.auth ? () => { revoke.reset(); setRevokeTarget(user) } : undefined} />
              : !lookup.isPending && <EmptyState title={t(Copy.Workspace.FindOrCreateAUser)} description={t(Copy.Workspace.LookUpAnAccountByEmailOr)}
                action={<button type="button" className={primaryButton} onClick={() => setCreating(true)}>{t(Copy.Workspace.CreateUser)}</button>} />}
      </div>

      <Modal open={Boolean(revokeTarget)} title={t(Copy.Workspace.RevokeWorkspaceAccess)} onClose={() => {
        if (!revoke.isPending) setRevokeTarget(undefined)
      }}>
        <p className="text-sm text-muted wrap-anywhere">{t(Copy.Workspace.RevokeAccessFor) + " "}{revokeTarget?.email}?</p>
        {revoke.isError && <ErrorState error={revoke.error} />}
        <div className="mt-4 flex flex-wrap justify-end gap-2">
          <button type="button" className={secondaryButton} disabled={revoke.isPending} onClick={() => setRevokeTarget(undefined)}>{t(Copy.Workspace.Cancel)}</button>
          <button type="button" className={primaryButton} disabled={revoke.isPending || !revokeTarget} onClick={() => {
            if (revokeTarget) revoke.mutate(revokeTarget.id)
          }}>{revoke.isPending ? t(Copy.Workspace.Revoking) : t(Copy.Workspace.RevokeAccess)}</button>
        </div>
      </Modal>
      <Modal open={creating} title={t(Copy.Workspace.NewUser)} onClose={() => setCreating(false)}>
        <CreateUserForm api={api} organization={organization} initialEmail={email} onCreated={(user) => {
          lookup.reset()
          setEmail(user.email)
          setCreated(user)
          setCreating(false)
        }} />
      </Modal>
    </section>
  )
}

function UserDetails({ user, created, onRevoke }: { user: User; created: boolean; onRevoke?: () => void }) {
  return (
    <section className="border-y border-line py-4">
      {created && <p role="status" className="mb-2 text-accent">{t(Copy.Workspace.UserCreated)}</p>}
      <h3 className="text-lg font-semibold wrap-anywhere">{user.name}</h3>
      <dl className="mt-3 grid grid-cols-[6rem_minmax(0,1fr)] gap-x-3 gap-y-1.5 text-sm wrap-anywhere">
        <dt className="text-muted">{t(Copy.Workspace.Email)}</dt><dd>{user.email}</dd>
        <dt className="text-muted">{t(Copy.Workspace.Id)}</dt><dd className="font-mono">{user.id}</dd>
        <dt className="text-muted">{t(Copy.Workspace.AccountType)}</dt><dd>{user.accountType === 'person' ? t(Copy.Workspace.Person) : t(Copy.Workspace.ServiceAccount)}</dd>
        <dt className="text-muted">{t(Copy.Workspace.Roles)}</dt><dd>{user.roles?.join(', ') || 'None'}</dd>
        {user.avatarUrl && <><dt className="text-muted">{t(Copy.Workspace.AvatarUrl)}</dt><dd>{user.avatarUrl}</dd></>}
      </dl>
      {onRevoke && <button type="button" onClick={onRevoke}
        className="mt-3 min-h-9 font-medium text-red-800 underline-offset-4 hover:underline">{t(Copy.Workspace.RevokeAccess)}</button>}
    </section>
  )
}

function CreateUserForm({ api, organization, initialEmail, onCreated }: {
  api: TaskSnipperApi
  organization: Organization
  initialEmail: string
  onCreated: (user: User) => void
}) {
  const [name, setName] = useState('')
  const [email, setEmail] = useState(initialEmail)
  const [accountType, setAccountType] = useState<UserCreate['accountType']>('person')
  const [avatarUrl, setAvatarUrl] = useState('')
  const [roles, setRoles] = useState('')
  const mutation = useIdempotentCreate(api.createUser, onCreated)

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!name.trim() || !email.trim() || mutation.isPending) return
    const roleEntries = splitEntries(roles)
    mutation.mutate({
      organizationId: organization.id, name: name.trim(), email: email.trim(), accountType,
      ...(avatarUrl.trim() && { avatarUrl: avatarUrl.trim() }),
      ...(roleEntries.length && { roles: roleEntries }),
    })
  }

  return (
    <form className="grid gap-3" onSubmit={submit}>
      <p className="text-muted wrap-anywhere">{organization.title}</p>
      <label className="grid gap-1.5 font-medium">{t(Copy.Workspace.Name)}<input className={fieldControl} value={name} required autoFocus onChange={(event) => setName(event.currentTarget.value)} />
      </label>
      <label className="grid gap-1.5 font-medium">{t(Copy.Workspace.Email)}<input type="email" className={fieldControl} value={email} required onChange={(event) => setEmail(event.currentTarget.value)} />
      </label>
      <label className="grid gap-1.5 font-medium">{t(Copy.Workspace.AccountType)}<select className={fieldControl} value={accountType} onChange={(event) => setAccountType(event.currentTarget.value === 'service' ? 'service' : 'person')}>
          <option value="person">{t(Copy.Workspace.Person)}</option><option value="service">{t(Copy.Workspace.ServiceAccount)}</option>
        </select>
      </label>
      <label className="grid gap-1.5 font-medium">{t(Copy.Workspace.AvatarUrl)}<input type="url" className={fieldControl} value={avatarUrl} onChange={(event) => setAvatarUrl(event.currentTarget.value)} />
      </label>
      <label className="grid gap-1.5 font-medium">{t(Copy.Workspace.Roles)}<input className={fieldControl} placeholder={t(Copy.Workspace.SeparateRolesWithCommas)} value={roles} onChange={(event) => setRoles(event.currentTarget.value)} />
      </label>
      {mutation.isError && <ErrorState error={mutation.error} />}
      <button type="submit" className={primaryButton + ' justify-self-end'} disabled={mutation.isPending || !name.trim() || !email.trim()}>
        {mutation.isPending ? t(Copy.Workspace.Creating) : t(Copy.Workspace.CreateUser)}
      </button>
    </form>
  )
}
