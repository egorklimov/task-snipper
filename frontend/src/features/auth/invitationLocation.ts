export const invitationRoute = '#/invite'

export function readInvitationRoute(hash: string) {
  const [path, query] = hash.split('?')
  return path === invitationRoute ? new URLSearchParams(query).get('token') ?? '' : null
}
