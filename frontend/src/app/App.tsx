import { Copy, t } from '../i18n'
import { useState } from 'react'
import { Modal } from '../shared/ui/ui'
import { ConnectedWorkspace } from './ConnectedWorkspace'
import { ConnectionSettings } from './ConnectionSettings'
import type { Connection } from './connection'

const initialConnection: Connection = {
  mode: import.meta.env.VITE_TASKSNIPPER_MODE === 'api' ? 'api' : 'mock',
  baseUrl: import.meta.env.VITE_TASKSNIPPER_API_BASE_URL?.trim() || '/v1',
}

export function App() {
  const [connection, setConnection] = useState(initialConnection)
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [version, setVersion] = useState(0)
  const openSettings = () => setSettingsOpen(true)

  return (
    <>
      <ConnectedWorkspace key={version} connection={connection} openSettings={openSettings} />
      <Modal open={settingsOpen} title={t(Copy.Workspace.ConnectionSettings)} onClose={() => setSettingsOpen(false)}>
        <ConnectionSettings connection={connection} onSave={(next) => {
          if (next.mode !== connection.mode || next.baseUrl !== connection.baseUrl) {
            setConnection(next)
            setVersion((value) => value + 1)
          }
          setSettingsOpen(false)
        }} />
      </Modal>
    </>
  )
}
