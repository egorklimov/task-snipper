import { Copy, t } from '../../../i18n'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ChevronDown, ChevronLeft, ExternalLink, Folder, Plus, Send, X } from 'lucide-react'
import { useCallback, useEffect, useId, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import type { AssistantChatRequest, AssistantSession, AssistantSessionDetail, AssistantSessionTurn, Organization, Project, TaskSnipperApi, WorkspaceAssistant } from '../../../api/client'
import { AssistantHistory } from './AssistantHistory'
import { AssistantMarkdown } from './AssistantMarkdown'
import { AssistantProjectPicker } from './AssistantProjectPicker'
import type { ProjectOption } from './AssistantProjectPicker'
import { StreamingAssistantReply } from './AssistantReply'
import { isActiveTurn } from '../turnState'
import { assistantHref, issueHref, projectHref } from '../../../shared/routing/workspaceLocation'
import { ErrorState, LoadingRows, PageNavigation, fieldControl, primaryButton, secondaryButton } from '../../../shared/ui/ui'
import { ProjectProgress, IssueDraft } from './AssistantActions'

type AssistantPanelProps = {
  api: TaskSnipperApi
  scope: string
  organization: Organization
  sessionId?: AssistantSession['sessionId']
  projectId?: Project['id']
  hasNotice: boolean
  onShowSession: (id: AssistantSession['sessionId']) => void
  onSelectProject: (id: Project['id'] | undefined) => void
  onConnect: () => void
}

export default function AssistantPanel(props: AssistantPanelProps) {
  if (!props.api.assistant) return (
    <section className="panel max-w-xl rounded-xl border border-line p-6">
      <h1 className="text-2xl font-[670] tracking-tight">{t(Copy.Assistant.Assistant)}</h1>
      <p className="mt-2 text-muted">{t(Copy.Assistant.ChatIsAvailableInRestApiMode)}</p>
      <button type="button" className={primaryButton + ' mt-4'} onClick={props.onConnect}>{t(Copy.Assistant.ConnectionSettings)}</button>
    </section>
  )
  return <AssistantWorkspace {...props} assistant={props.api.assistant} />
}

type Submission = {
  body: AssistantChatRequest
  key: string
  location: string
}

function AssistantWorkspace({ api, assistant, scope, organization, sessionId, projectId, hasNotice, onShowSession, onSelectProject }: AssistantPanelProps & {
  assistant: WorkspaceAssistant
}) {
  const orgId = organization.id
  const client = useQueryClient()
  const [historyPage, setHistoryPage] = useState(1)
  const [message, setMessage] = useState('')
  const [failed, setFailed] = useState<Submission>()
  const [pickingProject, setPickingProject] = useState(false)
  const [choice, setChoice] = useState<{ turnId: AssistantSessionTurn['turnId']; option: ProjectOption }>()
  const pickerId = useId()
  const projectTrigger = useRef<HTMLButtonElement>(null)
  const composer = useRef<HTMLTextAreaElement>(null)
  const sending = useRef(false)
  const transcript = useRef<HTMLDivElement>(null)
  const transcriptContent = useRef<HTMLDivElement>(null)
  const followLatest = useRef(true)
  const acceptedRequests = useRef(new Map<AssistantSessionTurn['turnId'], AssistantChatRequest>())
  const historyKey = [scope, 'assistant-history', orgId]
  const history = useQuery({
    queryKey: [...historyKey, historyPage],
    queryFn: ({ signal }) => assistant.listSessions(orgId, { page: historyPage, pageSize: 12 }, signal),
  })
  const conversation = useQuery({
    queryKey: [scope, 'assistant-session', orgId, sessionId],
    enabled: sessionId !== undefined,
    queryFn: ({ signal }) => assistant.getSession(orgId, sessionId!, signal),
  })
  const contextProjectId = conversation.data?.session.projectId ?? (sessionId === undefined ? projectId : undefined)
  const project = useQuery({
    queryKey: [scope, 'project', contextProjectId],
    enabled: contextProjectId != null,
    queryFn: () => api.getProject(contextProjectId!),
  })
  const catalog = useQuery({
    queryKey: [scope, 'projects', orgId, 'catalog'],
    enabled: sessionId === undefined && pickingProject,
    queryFn: ({ signal }) => api.listProjects(orgId, signal),
  })
  const projectLabel = project.data?.organizationId === orgId ? project.data.title
    : catalog.data?.find(({ id }) => id === contextProjectId)?.title
  const turns = conversation.data?.turns ?? []
  const active = turns.some(isActiveTurn)
  const chosenProject = choice?.turnId === turns.at(-1)?.turnId ? choice?.option : undefined
  const outgoingMessage = message.trim() || chosenProject?.title
  const outgoing = outgoingMessage
    ? sessionId
      ? { sessionId, message: outgoingMessage, selectedProjectId: chosenProject?.projectId }
      : { projectId, message: outgoingMessage }
    : undefined

  useEffect(() => {
    setFailed(undefined)
    setMessage('')
    setChoice(undefined)
    setPickingProject(false)
    followLatest.current = true
  }, [sessionId])

  useEffect(() => {
    const viewport = transcript.current
    const content = transcriptContent.current
    if (!viewport || !content) return
    const observer = new ResizeObserver(() => {
      if (followLatest.current) viewport.scrollTop = viewport.scrollHeight
    })
    observer.observe(content)
    return () => observer.disconnect()
  }, [])

  const saveSnapshot = useCallback((snapshot: AssistantSessionTurn) => {
    client.setQueryData<AssistantSessionDetail>([scope, 'assistant-session', orgId, snapshot.sessionId], (current) => current && ({
      ...current,
      turns: current.turns.map((turn) => turn.turnId === snapshot.turnId ? snapshot : turn),
    }))
    void client.invalidateQueries({ queryKey: [scope, 'assistant-history', orgId] })
  }, [client, orgId, scope])

  const submit = useMutation({
    mutationFn: (request: Submission) => assistant.submitTurn(orgId, request.body, request.key),
    onError: (_error, request) => {
      if (window.location.hash === request.location) setFailed(request)
    },
    onSuccess: async (accepted, request) => {
      acceptedRequests.current.set(accepted.turnId, { ...request.body, sessionId: accepted.sessionId, projectId: undefined })
      const now = new Date().toISOString()
      const key = [scope, 'assistant-session', orgId, accepted.sessionId]
      await client.cancelQueries({ queryKey: key })
      client.setQueryData<AssistantSessionDetail>(key, (current) => {
        if (current?.turns.some(({ turnId }) => turnId === accepted.turnId)) return current

        return {
          session: current?.session ?? {
            sessionId: accepted.sessionId, title: request.body.message, projectId: request.body.projectId, createdAt: now, updatedAt: now,
          },
          turns: [...(current?.turns ?? []), {
            sessionId: accepted.sessionId, turnId: accepted.turnId, message: request.body.message, status: 'queued',
            reply: '', issues: [], blocks: [], lastEventId: '0', createdAt: now, updatedAt: now,
          }],
        }
      })
      void client.invalidateQueries({ queryKey: historyKey })
      if (window.location.hash === request.location) {
        setMessage('')
        setChoice(undefined)
        setPickingProject(false)
        setFailed(undefined)
        onShowSession(accepted.sessionId)
      }
    },
    onSettled: () => { sending.current = false },
  })

  function send(body: AssistantChatRequest) {
    if (sending.current || active || (sessionId !== undefined && !conversation.data)) return
    const location = window.location.hash
    const previous = failed?.location === location && JSON.stringify(failed.body) === JSON.stringify(body) ? failed : undefined
    sending.current = true
    followLatest.current = true
    submit.mutate(previous ?? { body, key: crypto.randomUUID(), location })
  }

  function sendMessage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (outgoing) send(outgoing)
  }

  function closeProjectPicker(id?: Project['id']) {
    setPickingProject(false)
    projectTrigger.current?.focus({ preventScroll: true })
    if (id !== projectId) onSelectProject(id)
  }

  const busy = active || submit.isPending
  const blocked = busy || (sessionId !== undefined && !conversation.data)
  const back = projectHref(orgId, contextProjectId ?? undefined)

  return (
    <section aria-label={t(Copy.Assistant.Assistant)}>
      <a href={back} className="mb-3 inline-flex min-h-9 items-center gap-1 rounded-md px-2 text-sm font-medium text-accent hover:bg-wash">
        <ChevronLeft size={16} aria-hidden />{contextProjectId != null ? t(Copy.Assistant.BackToProject) : t(Copy.Assistant.AllProjects)}
      </a>
      <div className={'panel grid min-h-[31rem] min-w-0 overflow-hidden rounded-xl border border-line md:grid-cols-[15rem_minmax(0,1fr)] md:grid-rows-[minmax(0,1fr)] '
        + (hasNotice ? 'md:h-[max(28rem,calc(100dvh-16rem))]' : 'md:h-[max(28rem,calc(100dvh-11rem))]')}>
        <aside aria-label={t(Copy.Assistant.ChatHistory)} className="flex min-h-0 min-w-0 flex-col border-b border-line bg-detail p-3 md:border-r md:border-b-0">
          <div className="mb-2 flex items-center justify-between gap-2">
            <h2 className="text-sm font-semibold">{t(Copy.Assistant.History)}</h2>
            <a href={assistantHref(orgId, undefined, contextProjectId ?? undefined)} className={secondaryButton}>
              <Plus size={14} aria-hidden />{" " + t(Copy.Assistant.NewChat)}</a>
          </div>
          {history.isError && <ErrorState error={history.error} retry={() => void history.refetch()} />}
          {history.isPending && <LoadingRows count={2} />}
          {history.data?.items.length === 0 && <p className="px-2 py-2 text-sm text-muted">{t(Copy.Assistant.NoChatsYet)}</p>}
          {history.data && history.data.items.length > 0 && <AssistantHistory key={historyPage}
            sessions={history.data.items} organizationId={orgId} currentSessionId={sessionId} />}
          <div className="shrink-0 [&>nav]:gap-1 [&>nav]:px-0 [&_button]:px-2 [&_span]:whitespace-nowrap">
            <PageNavigation label={t(Copy.Assistant.ChatHistoryPages)} page={historyPage} hasNext={Boolean(history.data?.hasNext)} onPage={setHistoryPage} />
          </div>
        </aside>

        <div className="flex min-h-0 min-w-0 flex-col">
          <header className="flex shrink-0 items-center gap-3 border-b border-line px-4 py-3 sm:px-6">
            <img src="/assistant-wombat.webp" width={46} height={46} alt="" className="size-11 shrink-0" />
            <div className="min-w-0">
              <h1 className="text-xl font-[670] tracking-tight wrap-anywhere">{conversation.data?.session.title || 'Assistant'}</h1>
              {sessionId !== undefined && contextProjectId != null && <p className="text-sm text-muted wrap-anywhere">
                {projectLabel ?? 'Project #' + contextProjectId}
              </p>}
              {sessionId === undefined && <button type="button" ref={projectTrigger} onClick={() => setPickingProject((open) => !open)}
                aria-expanded={pickingProject} aria-controls={pickingProject ? pickerId : undefined} disabled={blocked}
                className="-ml-1.5 mt-0.5 inline-flex min-h-8 max-w-full items-center gap-1.5 rounded-md px-1.5 text-sm text-muted hover:bg-wash disabled:opacity-60">
                <Folder size={14} className="shrink-0" aria-hidden />
                <span className="min-w-0 truncate">{projectLabel ?? (projectId === undefined ? 'All projects' : 'Project #' + projectId)}</span>
                <ChevronDown size={14} className="shrink-0" aria-hidden />
              </button>}
            </div>
          </header>

          {sessionId === undefined && pickingProject && <div id={pickerId}
            className="shrink-0 border-b border-line bg-detail px-4 py-2 sm:px-6"
            onKeyDown={(event) => {
              if (event.key === 'Escape') {
                event.preventDefault()
                setPickingProject(false)
                projectTrigger.current?.focus({ preventScroll: true })
              }
            }}>
            {catalog.isPending ? <LoadingRows count={2} />
              : catalog.isError ? <ErrorState error={catalog.error} retry={() => void catalog.refetch()} />
              : <AssistantProjectPicker label={t(Copy.Assistant.ChatProject)} options={catalog.data.map(({ id, title }) => ({ projectId: id, title }))}
                selectedId={projectId} disabled={blocked} autoFocus onSelect={({ projectId }) => closeProjectPicker(projectId)}
                onClear={() => closeProjectPicker()} />}
          </div>}

          <div ref={transcript} className="max-h-[55dvh] min-h-0 flex-1 overflow-y-auto md:max-h-none" onScroll={(event) => {
            const viewport = event.currentTarget
            followLatest.current = viewport.scrollHeight - viewport.scrollTop - viewport.clientHeight < 32
          }}>
            <div ref={transcriptContent} className="grid grid-cols-[minmax(0,1fr)] content-start gap-5 p-4 sm:px-6 sm:py-5">
              {sessionId !== undefined && conversation.isPending && <LoadingRows count={3} />}
              {sessionId !== undefined && conversation.isError && <ErrorState error={conversation.error} retry={() => void conversation.refetch()} />}
              {sessionId === undefined && <p className="text-sm text-muted">{t(Copy.Assistant.FindATaskOrAskAboutProject)}</p>}
              {turns.map((turn, index) => (
                <article key={turn.turnId} className="grid grid-cols-[minmax(0,1fr)] gap-3">
                  <p className="ml-auto max-w-[85%] rounded-lg bg-selected px-3 py-2 whitespace-pre-wrap wrap-anywhere">{turn.message}</p>
                  <div className="grid min-w-0 gap-3 rounded-lg bg-detail px-3 py-3">
                    {isActiveTurn(turn)
                      ? <StreamingAssistantReply assistant={assistant} organizationId={orgId} turn={turn} onSnapshot={saveSnapshot} />
                      : turn.reply && <AssistantMarkdown reply={turn.reply} />}
                    {turn.blocks?.map((block, blockIndex) => {
                      if (block.type === 'project_choices') return index === turns.length - 1 && block.options.length > 0 && (
                        <div key={blockIndex} className="min-w-0 rounded-lg border border-line bg-surface p-2">
                          <p className="px-2 pt-1.5 pb-2 text-sm font-semibold">{t(Copy.Assistant.ChooseAProject)}</p>
                          <AssistantProjectPicker label={t(Copy.Assistant.ChooseAProject)} options={block.options}
                            selectedId={chosenProject?.projectId} disabled={blocked}
                            onSelect={(option) => {
                              setChoice({ turnId: turn.turnId, option })
                              composer.current?.focus({ preventScroll: true })
                            }} />
                        </div>
                      )
                      if (block.type === 'project_progress') return <ProjectProgress key={blockIndex} block={block} organizationId={orgId} />
                      return null
                    })}
                    {turn.issues.length > 0 && <ul aria-label={t(Copy.Assistant.RelatedTasks)} className="divide-y divide-line rounded-lg border border-line bg-surface">
                      {turn.issues.map((issue) => <li key={issue.id}>
                        <a href={issueHref(orgId, issue.projectId, issue.shortId)}
                          className="flex min-w-0 items-center gap-2 px-3 py-2 text-sm text-accent hover:underline">
                          <span className="shrink-0 font-semibold">{issue.shortId}</span>
                          <span className="min-w-0 flex-1 wrap-anywhere">{issue.title}</span>
                          <ExternalLink size={14} className="shrink-0" aria-hidden />
                        </a>
                      </li>)}
                    </ul>}
                    {turn.pendingIssue && <IssueDraft key={turn.pendingIssue.draftId} draft={turn.pendingIssue}
                      disabled={blocked || index !== turns.length - 1} onConfirm={(confirmedIssue) => {
                        send({ sessionId: turn.sessionId, message: 'Create this task.', confirmedIssue })
                      }} />}
                    {turn.status === 'failed' && <ErrorState error={new Error(turn.failureReason || 'The reply failed.')}
                      retry={busy || index !== turns.length - 1
                        || (turn.message === 'Create this task.' && !acceptedRequests.current.has(turn.turnId)) ? undefined : () => {
                        send(acceptedRequests.current.get(turn.turnId) ?? { sessionId: turn.sessionId, message: turn.message })
                      }} />}
                  </div>
                </article>
              ))}
              {submit.isPending && <p role="status" className="text-sm text-muted">{t(Copy.Assistant.Sending)}</p>}
              {failed && submit.isError && <ErrorState error={submit.error}
                retry={failed.body.confirmedIssue || JSON.stringify(failed.body) === JSON.stringify(outgoing)
                  ? () => send(failed.body) : undefined} />}
            </div>
          </div>

          <form onSubmit={sendMessage} className="grid shrink-0 gap-2 border-t border-line p-4 sm:px-6">
            {chosenProject && <div className="flex min-w-0 items-center gap-2" role="group" aria-label={t(Copy.Assistant.ProjectForNextMessage)}>
              <span className="inline-flex max-w-full min-w-0 items-center gap-1.5 rounded-md bg-selected pl-2 text-xs font-medium text-accent">
                <Folder size={13} className="shrink-0" aria-hidden />
                <span className="min-w-0 truncate" title={chosenProject.title}>{chosenProject.title}</span>
                <button type="button" aria-label={t(Copy.Assistant.ClearSelectedProject)} title={t(Copy.Assistant.ClearSelectedProject)} disabled={blocked}
                  className="inline-flex size-8 shrink-0 items-center justify-center rounded-md hover:bg-surface/65"
                  onClick={() => { setChoice(undefined); composer.current?.focus({ preventScroll: true }) }}>
                  <X size={14} aria-hidden />
                </button>
              </span>
            </div>}
            <div className="flex min-w-0 items-end gap-2">
              <textarea ref={composer} className={fieldControl + ' min-h-10'} aria-label={t(Copy.Assistant.Message)}
                placeholder={chosenProject ? t(Copy.Assistant.ContinueWithThisProject) : t(Copy.Assistant.MessageTheAssistant)}
                rows={2} maxLength={6000} required={!chosenProject} disabled={blocked} value={message} onChange={(event) => setMessage(event.currentTarget.value)} />
              <button type="submit" className={primaryButton} disabled={blocked || !outgoing} aria-label={t(Copy.Assistant.SendMessage)} title={t(Copy.Assistant.SendMessage)}>
                <Send size={16} aria-hidden />
              </button>
            </div>
          </form>
        </div>
      </div>
    </section>
  )
}
