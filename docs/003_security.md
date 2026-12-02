# 003 Security

## Server-side sessions

An account is a sign-in identity. A linked row in `users` is the account's
profile and roles in one organization. Project memberships and issue
visibility rules continue to use the organization's user ID.

The browser receives an HttpOnly, SameSite=Lax cookie. PostgreSQL holds its
digest and expiry, so either API replica can validate it. HTTPS is required
with the default `AUTH_SECURE_COOKIE=true`. Set `AUTH_ORIGIN` to the browser's
public origin when TLS terminates at a proxy. For loopback-only HTTP testing,
set `AUTH_SECURE_COOKIE=false`. A CLI request that changes state and omits
`Origin` must send `X-CSRF-Protection: 1`.

## Invitations and revocation

For an existing organization with no signed-in administrator, run the
bootstrap command in the API environment:

```sh
python -m tasksnipper_api.features.auth.admin bootstrap-invite 1 admin@example.com
```

Add `--target-user-id` when the address already belongs to an existing
workspace profile. On an empty database, the operator first provisions the
initial organization. Share the one-time token over the intended private
channel.

1. POST the token, name, and password to `/v1/auth/invitations/accept` to
   register. An existing account first signs in at `/v1/auth/sessions` and
   accepts using its session and the token.
2. Use `/v1/auth/me` to read active memberships. Administrators can issue,
   list, and revoke pending invitations using the organization's API. Only
   creation returns the token. Delivery is handled by the administrator.
3. Revoke a membership to remove that workspace's access while keeping
   attribution. Logout revokes the browser's current session. An operator
   can block the whole account using
   `python -m tasksnipper_api.features.auth.admin disable-account ACCOUNT_ID`.

The assistant receives the signed-in workspace user. It rechecks access when
processing a turn. Ingestion and analytics keep the requesting account and
recheck administrator access in their workers. SSE checks access before
emitting data and closes the stream once authorization fails.

## API-first

[OpenAPI](spec/openapi.yaml) defines the authentication scheme, the auth endpoints,
and the SSE handshake. [AsyncAPI](spec/asyncapi.yaml) describes event payloads.
Regenerate the FastAPI bindings with `datamodel-codegen` after contract changes.
The generated cookie dependency calls the app's authorizer and supplies the
authenticated session to protected controllers.

## OIDC extension

After the login callback validates the provider response, resolve
`(issuer, subject)` through `auth_identities` and issue the same local
session. Linking an external identity is an explicit account action.
[OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html#ClaimStability)
