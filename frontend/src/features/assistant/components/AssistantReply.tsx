import { Copy, t } from '../../../i18n'
import { useEffect, useState } from 'react'
import { ApiError } from '../../../api/client'
import type { AssistantSessionTurn, AssistantTurnPath, AssistantTurnStage, WorkspaceAssistant } from '../../../api/client'
import { AssistantMarkdown } from './AssistantMarkdown'
import { ErrorState } from '../../../shared/ui/ui'

const stageLabels: Record<AssistantTurnStage, string> = {
  reading_issue: 'Reading task',
  finding_issues: 'Finding related tasks',
  summarizing_project: 'Summarizing project',
  preparing_draft: 'Preparing draft',
  saving_issue: 'Saving task',
  replying: 'Replying',
}

import { isActiveTurn } from '../turnState'

function cursorValue(cursor: string) {
  return /^\d+$/.test(cursor) ? BigInt(cursor) : 0n
}

function waitForReconnect(signal: AbortSignal) {
  return new Promise<void>((resolve) => {
    const timer = window.setTimeout(done, 1000)
    function done() {
      window.clearTimeout(timer)
      signal.removeEventListener('abort', done)
      resolve()
    }
    signal.addEventListener('abort', done, { once: true })
  })
}

export function StreamingAssistantReply({ assistant, organizationId, turn, onSnapshot }: {
  assistant: WorkspaceAssistant
  organizationId: AssistantTurnPath['organizationId']
  turn: AssistantSessionTurn
  onSnapshot: (turn: AssistantSessionTurn) => void
}) {
  const [preview, setPreview] = useState(turn)
  const [error, setError] = useState<unknown>()
  const [retry, setRetry] = useState(0)

  useEffect(() => {
    const lifetime = new AbortController()
    const path = { organizationId, sessionId: turn.sessionId, turnId: turn.turnId }
    let connection: AbortController | undefined

    async function run() {
      let snapshot = turn
      if (retry > 0) {
        snapshot = await assistant.getTurn(path, lifetime.signal)
        if (!isActiveTurn(snapshot)) {
          onSnapshot(snapshot)
          return
        }
      }
      while (!lifetime.signal.aborted) {
        let cursor = cursorValue(snapshot.lastEventId)
        let draft = snapshot
        let requestedSnapshot = false
        const stream = new AbortController()
        connection = stream
        setPreview(snapshot)
        setError(undefined)

        try {
          await assistant.streamTurn(path, snapshot.lastEventId, stream.signal, (event) => {
            if (lifetime.signal.aborted || stream.signal.aborted) return
            if (event.kind === 'snapshot') {
              requestedSnapshot = true
              stream.abort()
              return
            }
            const received = cursorValue(event.cursor)
            if (received <= cursor) return
            cursor = received
            if (event.kind === 'delta') {
              draft = { ...draft, reply: draft.reply + event.delta }
            } else if (event.status === 'succeeded' || event.status === 'failed') {
              requestedSnapshot = true
              stream.abort()
              return
            } else {
              draft = { ...draft, status: event.status, stage: event.stage }
            }
            setPreview(draft)
          })
        } catch (failure) {
          if (failure instanceof ApiError && [401, 403, 404].includes(failure.status)) throw failure
        }
        if (lifetime.signal.aborted) return

        snapshot = await assistant.getTurn(path, lifetime.signal)
        if (lifetime.signal.aborted) return
        if (!isActiveTurn(snapshot)) {
          onSnapshot(snapshot)
          return
        }

        if (!requestedSnapshot || cursorValue(snapshot.lastEventId) <= cursor) {
          await waitForReconnect(lifetime.signal)
        }
      }
    }

    void run().catch((failure) => {
      if (!lifetime.signal.aborted) setError(failure)
    })
    return () => { lifetime.abort(); connection?.abort() }
  }, [assistant, onSnapshot, organizationId, retry, turn])

  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-2">
      {preview.reply && <AssistantMarkdown reply={preview.reply} />}
      <p className="text-sm text-muted" role="status">{preview.stage ? stageLabels[preview.stage] : t(Copy.Assistant.WaitingForReply)}</p>
      {error !== undefined && <ErrorState error={error} retry={() => setRetry((value) => value + 1)} />}
    </div>
  )
}
