# Issue updates with a PostgreSQL outbox

## How delivery works

1. Each issue create, edit, status change, or delete writes an event to
   `outbox_events` in the same transaction as the issue change. The transaction
   also calls `pg_notify('issue_updates', event_id)` with the event UUID as text.
2. PostgreSQL delivers the notification after commit to every session that is
   already listening on that channel in the same database. A rollback discards
   the issue change, the event row, and the notification. [PostgreSQL LISTEN](https://www.postgresql.org/docs/16/sql-listen.html) · [PostgreSQL NOTIFY](https://www.postgresql.org/docs/16/sql-notify.html)
3. Each API process keeps one listener connection open. It reads the event by ID
   and streams it to local SSE subscribers for that organization. A write through
   replica A can therefore refresh a browser connected to replica B.

## Benefits and trade-offs

- A single database transaction keeps the issue and its event consistent.
  PostgreSQL provides live fan-out across API replicas with no additional broker.
- Notifications reach connected listeners only. The browser fetches current REST
  state on every SSE `ready` event, including after a reconnect. The stream
  provides live updates without replaying past events.
- Each API process uses one database connection for listening and reads the
  event once per notification. Subscriber queues are bounded. A slow subscriber
  reconnects and fetches a fresh snapshot.
- Outbox rows accumulate until a retention policy deletes them. Retention must
  allow enough time for any durable consumers to finish processing.

## Future consumers

Email and automation can consume the same stored events independently. Each
consumer would need its own delivery state, for example a record keyed by
`(consumer_name, event_id)`, and idempotent handling of retries. SSE uses live
notifications and a REST refresh to recover. [Transactional outbox pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html)
