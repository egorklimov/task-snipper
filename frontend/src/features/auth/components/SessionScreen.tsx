import { Copy, t } from '../../../i18n'
import { BrandMark } from '../../../shared/ui/BrandMark'
import { Settings2 } from 'lucide-react'
import { useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { ApiError } from '../../../api/client'
import type { CurrentAccount, Membership, WorkspaceAuth } from '../../../api/client'
import { ErrorState, fieldControl, iconButton, primaryButton, textButton, workspaceWidth } from '../../../shared/ui/ui'

export function SessionFrame({ openSettings, children }: { openSettings: () => void; children: ReactNode }) {
  return (
    <>
      <header className="toolbar border-b border-line">
        <div className={workspaceWidth + ' flex min-h-14 items-center justify-between'}>
          <span className="wordmark">
            <BrandMark />{t(Copy.Auth.Tasksnipper)}</span>
          <button type="button" className={iconButton} aria-label={t(Copy.Auth.ConnectionSettings)} title={t(Copy.Auth.ConnectionSettings)} onClick={openSettings}>
            <Settings2 size={17} aria-hidden />
          </button>
        </div>
      </header>
      <main className={workspaceWidth + ' pt-8 pb-12 sm:pt-14'}>
        <section className="panel mx-auto max-w-md border-y border-line p-5 sm:p-7">{children}</section>
      </main>
    </>
  )
}

export function SessionScreen({ auth, account, invitation, endpoint, organizationLink, onSignedIn, onAccepted }: {
  auth: WorkspaceAuth
  account: CurrentAccount | null
  invitation: string | null
  endpoint: string
  organizationLink: boolean
  onSignedIn: (invitationToken?: string) => Promise<void>
  onAccepted: (membership: Membership) => Promise<void>
}) {
  const [accepting, setAccepting] = useState(invitation !== null)
  const [token, setToken] = useState(invitation ?? '')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>()
  const showInvitation = accepting || Boolean(account && invitation !== null)
  const origin = new URL(endpoint, window.location.href).origin

  function switchForm() {
    setAccepting(!showInvitation)
    setError(undefined)
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    const form = event.currentTarget
    const fields = new FormData(form)
    const password = String(fields.get('password') ?? '')
    setBusy(true)
    setError(undefined)

    try {
      if (showInvitation) {
        const membership = await auth.acceptInvitation({
          token: token.trim(),
          ...(!account && { name: String(fields.get('name') ?? '').trim(), password }),
        })
        await onAccepted(membership)
      } else {
        await auth.signIn({ email: String(fields.get('email') ?? '').trim(), password })
        await onSignedIn(token.trim() || undefined)
      }
    } catch (failure) {
      setError(failure)
    } finally {
      const field = form.elements.namedItem('password')
      if (field instanceof HTMLInputElement) field.value = ''
      setBusy(false)
    }
  }

  const mustSignIn = showInvitation && !account && error instanceof ApiError && error.status === 409
  const heading = showInvitation ? 'Accept invitation' : 'Sign in'

  return (
    <>
      <h1 className={(showInvitation ? 'mb-4 ' : 'mb-1 ') + 'text-[2.4rem] font-normal tracking-tight'}>{heading}</h1>
      {!showInvitation && (invitation !== null || token || organizationLink) && <p className="mb-4 text-sm text-muted">
        {invitation !== null || token ? t(Copy.Auth.SignInToAcceptYourOrganizationInvitation)
          : organizationLink ? t(Copy.Auth.SignInToOpenTheOrganizationFrom)
          : t(Copy.Auth.SignInToYourWorkspace)}
      </p>}
      {origin !== window.location.origin && <p className="mb-4 text-sm text-muted wrap-anywhere">{origin}</p>}
      <form key={heading} onSubmit={(event) => void submit(event)} className="grid gap-3">
        {showInvitation ? <label className="grid gap-1.5 font-medium">{t(Copy.Auth.InvitationToken)}<input name="token" className={fieldControl} value={token} onChange={(event) => setToken(event.currentTarget.value)}
            required minLength={43} maxLength={43} autoComplete="off" spellCheck={false} disabled={busy} />
        </label> : <label className="grid gap-1.5 font-medium">{t(Copy.Auth.Email)}<input name="email" type="email" className={fieldControl} required autoComplete="username" disabled={busy} />
        </label>}
        {showInvitation && !account && <label className="grid gap-1.5 font-medium">{t(Copy.Auth.Name)}<input name="name" className={fieldControl} required maxLength={200} autoComplete="name" disabled={busy} />
        </label>}
        {(!showInvitation || !account) && <label className="grid gap-1.5 font-medium">{t(Copy.Auth.Password)}<input name="password" type="password" className={fieldControl} required minLength={showInvitation ? 12 : 1}
            maxLength={256} autoComplete={showInvitation ? 'new-password' : 'current-password'} disabled={busy} />
        </label>}
        {error !== undefined && <ErrorState error={error} />}
        <div className="flex flex-wrap items-center gap-3">
          <button type="submit" className={primaryButton} disabled={busy}>{busy ? t(Copy.Auth.PleaseWait) : heading}</button>
          {!account && <button type="button" className={textButton} onClick={switchForm} disabled={busy}>
            {showInvitation ? (mustSignIn ? 'Sign in to accept' : 'Already have an account?') : t(Copy.Auth.UseAnInvitation)}
          </button>}
        </div>
      </form>
    </>
  )
}
