import type { AssistantSessionTurn } from '../../api/client'

export function isActiveTurn(turn: AssistantSessionTurn) {
  return turn.status === 'queued' || turn.status === 'running'
}
