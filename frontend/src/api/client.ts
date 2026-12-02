import { traceAction } from '../observability/actions'
import { createClient } from './generated/client'
import * as sdk from './generated/sdk.gen'
import type {
  CurrentAccount, InvitationAcceptance, InvitationCreate, IssuedInvitation, Membership, OrganizationInvitation, PasswordSignIn,
  AddIssueCommentResponses, AssistantChatRequest, AssistantEventCursor, AssistantSession, AssistantSessionDetail, AssistantSessionTurn,
  AssistantTurnAccepted, AssistantTurnStage, AssistantTurnStatus, GetAssistantTurnData, SubmitAssistantTurnResponses, ChangeIssueStatusData, Comment, CommentCreate, CommentUpdate,
  CreateIssueResponses, CreateOrganizationAnalyticsReportResponses, CreateOrganizationResponses, CreateProjectResponses, CreateUserResponses,
  DeleteIssueCommentResponses, DeleteIssueResponses, DeleteOrganizationResponses, DeleteProjectResponses,
  IngestionImport, IngestionImportAccepted, IngestionImportCreate, IngestionProvider, IngestionSourceOrganizationPage, IngestionSourceProjectPage, IssueIndexStatus,
  ListProjectsData, StartIngestionImportResponses, Issue, IssueCreate, IssueUpdate, LinkIssuesData, LinkIssuesResponses, Organization, OrganizationCreate,
  OrganizationAnalyticsReport, OrganizationAnalyticsReportAccepted, OrganizationAnalyticsReportCreate, OrganizationAnalyticsReportSummary,
  OrganizationPage, OrganizationUpdate, Project, ProjectCreate, ProjectReplace, ProjectUpdate, User, UserCreate,
} from './generated/types.gen'

export type {
  CurrentAccount, IssuedInvitation, Membership,
  AssistantChatRequest, AssistantIssueDraft, AssistantSession, AssistantSessionDetail, AssistantSessionTurn, AssistantTurnStage,
  IngestionImport, IngestionImportCreate, IngestionProjectMapping, IngestionProvider, IngestionSourceOrganization, IngestionSourceProject,
  Comment, Issue, IssueCreate, IssueIndexStatus, IssueUpdate, Organization,
  Project, ProjectUpdate, User, UserCreate,
} from './generated/types.gen'
export type Report = OrganizationAnalyticsReport
export type ReportFilters = OrganizationAnalyticsReportCreate
export type ReportSummary = OrganizationAnalyticsReportSummary
export type IssueLink = LinkIssuesData['body']
type StatusChange = ChangeIssueStatusData['body']
export type PageRequest = Required<Pick<NonNullable<ListProjectsData['query']>, 'page' | 'pageSize'>>
export type Page<T> = Omit<OrganizationPage, 'items'> & { items: T[] }

const issueChangeEvents = ['issue.created', 'issue.updated', 'issue.deleted'] as const
type IssueChangeType = (typeof issueChangeEvents)[number]
type IssueChange = {
  eventType: IssueChangeType
  issueId: Issue['id']
  projectId: Project['id']
}
type IssueStreamMessage = { eventType: 'ready' } | IssueChange

function isEntityId(value: unknown): value is number {
  return typeof value === 'number' && Number.isSafeInteger(value) && value > 0
}

function readEvent(event: MessageEvent, eventType: string) {
  try {
    const data: unknown = JSON.parse(event.data)
    if (data && typeof data === 'object' && 'eventType' in data && data.eventType === eventType) return data
  } catch {
    // A later valid event or ready message will refresh the data through REST.
  }
}

function readOrganizationEvent(event: MessageEvent, eventType: string, organizationId: Organization['id']) {
  const data = readEvent(event, eventType)
  if (data && 'organizationId' in data && data.organizationId === organizationId) return data
}

function readIssueChange(event: MessageEvent, eventType: IssueChangeType, organizationId: Organization['id']): IssueChange | undefined {
  const data = readOrganizationEvent(event, eventType, organizationId)
  if (data && 'projectId' in data && isEntityId(data.projectId) && 'issueId' in data && isEntityId(data.issueId)) {
    return { eventType, projectId: data.projectId, issueId: data.issueId }
  }
}

export type IngestionProgress = Pick<IngestionImport, 'status' | 'phase' | 'counts'> & { occurredAt: string }
type IngestionStreamMessage = { type: 'ready' } | { type: 'disconnected' } | { type: 'progress'; progress: IngestionProgress }

function isCount(value: unknown): value is number {
  return typeof value === 'number' && Number.isSafeInteger(value) && value >= 0
}

function readIngestionProgress(event: MessageEvent, eventType: string, importId: IngestionImport['importId']): IngestionProgress | undefined {
  const data = readEvent(event, eventType)
  if (!data || !('importId' in data) || data.importId !== importId ||
    !('occurredAt' in data) || typeof data.occurredAt !== 'string' || !Number.isFinite(Date.parse(data.occurredAt)) ||
    !('status' in data) || !('phase' in data) || !('counts' in data)) return

  const { status, phase, counts, occurredAt } = data
  if (status !== 'queued' && status !== 'running' && status !== 'succeeded' && status !== 'failed') return
  if (phase !== 'queued' && phase !== 'organization' && phase !== 'users' && phase !== 'projects' && phase !== 'issues' && phase !== 'finished') return
  if (!counts || typeof counts !== 'object' ||
    !('users' in counts) || !isCount(counts.users) ||
    !('projects' in counts) || !isCount(counts.projects) ||
    !('issues' in counts) || !isCount(counts.issues) ||
    !('issueProjectsCompleted' in counts) || !isCount(counts.issueProjectsCompleted)) return

  return { status, phase, occurredAt, counts: {
    users: counts.users, projects: counts.projects, issues: counts.issues, issueProjectsCompleted: counts.issueProjectsCompleted,
  } }
}

export type AssistantTurnPath = GetAssistantTurnData['path']
type AssistantEvent =
  | { kind: 'snapshot' }
  | { kind: 'delta'; cursor: AssistantEventCursor; delta: string }
  | { kind: 'status'; cursor: AssistantEventCursor; status: AssistantTurnStatus; stage?: AssistantTurnStage }

export interface WorkspaceAssistant {
  listSessions(organizationId: Organization['id'], query: PageRequest, signal?: AbortSignal): Promise<Page<AssistantSession>>
  getSession(organizationId: Organization['id'], sessionId: AssistantSession['sessionId'], signal?: AbortSignal): Promise<AssistantSessionDetail>
  submitTurn(organizationId: Organization['id'], body: AssistantChatRequest, key: string): Promise<AssistantTurnAccepted>
  getTurn(path: AssistantTurnPath, signal?: AbortSignal): Promise<AssistantSessionTurn>
  streamTurn(path: AssistantTurnPath, after: AssistantEventCursor, signal: AbortSignal, receive: (event: AssistantEvent) => void): Promise<void>
}

const stages: readonly AssistantTurnStage[] = [
  'reading_issue', 'finding_issues', 'summarizing_project', 'preparing_draft', 'saving_issue', 'replying',
]

function readAssistantEvent(event: { data: unknown; event?: string; id?: string }, path: AssistantTurnPath): AssistantEvent | undefined {
  const { data } = event
  if (!data || typeof data !== 'object' ||
    !('organizationId' in data) || data.organizationId !== path.organizationId ||
    !('sessionId' in data) || data.sessionId !== path.sessionId ||
    !('turnId' in data) || data.turnId !== path.turnId) return

  if (event.event === 'assistant.snapshot.required') return { kind: 'snapshot' }
  if (!event.id || !/^\d+$/.test(event.id)) return
  const cursor = event.id
  if (event.event === 'assistant.reply.delta' && 'delta' in data && typeof data.delta === 'string') {
    return { kind: 'delta', cursor, delta: data.delta }
  }
  if (event.event !== 'assistant.turn.status' || !('status' in data)) return
  const { status } = data
  if (status !== 'queued' && status !== 'running' && status !== 'succeeded' && status !== 'failed') return
  const rawStage = 'stage' in data ? data.stage : undefined
  const stage = stages.find((item) => item === rawStage)
  return { kind: 'status', cursor, status, stage }
}

export interface WorkspaceAuth {
  currentAccount(signal?: AbortSignal): Promise<CurrentAccount | null>
  signIn(body: PasswordSignIn): Promise<void>
  signOut(): Promise<void>
  acceptInvitation(body: InvitationAcceptance): Promise<Membership>
  listInvitations(organizationId: Organization['id'], signal?: AbortSignal): Promise<OrganizationInvitation[]>
  createInvitation(organizationId: Organization['id'], body: InvitationCreate): Promise<IssuedInvitation>
  revokeInvitation(organizationId: Organization['id'], invitationId: OrganizationInvitation['id']): Promise<void>
  revokeMembership(organizationId: Organization['id'], userId: Membership['userId']): Promise<void>
}

export interface TaskSnipperApi {
  auth?: WorkspaceAuth
  assistant?: WorkspaceAssistant
  getIssueIndexStatus?(organizationId: Organization['id'], signal?: AbortSignal): Promise<IssueIndexStatus>
  listIngestionSources(provider: IngestionProvider, pageSize: number, pageToken?: string, signal?: AbortSignal): Promise<IngestionSourceOrganizationPage>
  listIngestionProjects(provider: IngestionProvider, sourceOrganizationId: string, pageSize: number, pageToken?: string, signal?: AbortSignal): Promise<IngestionSourceProjectPage>
  startIngestion(body: IngestionImportCreate, key?: string): Promise<IngestionImportAccepted>
  getIngestion(importId: IngestionImport['importId'], signal?: AbortSignal): Promise<IngestionImport>
  subscribeToIngestion?(importId: IngestionImport['importId'], onMessage: (message: IngestionStreamMessage) => void): () => void
  subscribeToIssueChanges?(organizationId: Organization['id'], onMessage: (message: IssueStreamMessage) => void): () => void
  subscribeToReportUpdates?(organizationId: Organization['id'], refresh: (reportId?: Report['reportId']) => void): () => void
  listReports(organizationId: Organization['id'], signal?: AbortSignal): Promise<ReportSummary[]>
  listReportsPage(organizationId: Organization['id'], query: PageRequest, signal?: AbortSignal): Promise<Page<ReportSummary>>
  getReport(organizationId: Organization['id'], reportId: Report['reportId'], signal?: AbortSignal): Promise<Report>
  createReport(organizationId: Organization['id'], body: ReportFilters, key?: string): Promise<OrganizationAnalyticsReportAccepted>
  listOrganizations(): Promise<Organization[]>
  getOrganization(organizationId: Organization['id']): Promise<Organization>
  createOrganization(body: OrganizationCreate, key?: string): Promise<Organization>
  updateOrganization(organizationId: Organization['id'], body: OrganizationUpdate): Promise<Organization>
  deleteOrganization(organizationId: Organization['id']): Promise<void>
  findUserByEmail(organizationId: Organization['id'], email: User['email']): Promise<User>
  createUser(body: UserCreate, key?: string): Promise<User>
  listProjects(organizationId: Organization['id'], signal?: AbortSignal): Promise<Project[]>
  listProjectsPage(organizationId: Organization['id'], query: PageRequest, signal?: AbortSignal): Promise<Page<Project>>
  getProject(projectId: Project['id']): Promise<Project>
  createProject(body: ProjectCreate, key?: string): Promise<Project>
  updateProject(projectId: Project['id'], body: ProjectUpdate): Promise<Project>
  replaceProject(projectId: Project['id'], body: ProjectReplace): Promise<Project>
  deleteProject(projectId: Project['id']): Promise<void>
  listIssues(projectId: Project['id'], title?: string, signal?: AbortSignal): Promise<Issue[]>
  listIssuesPage(projectId: Project['id'], query: PageRequest, title?: string, signal?: AbortSignal): Promise<Page<Issue>>
  getIssue(issueId: Issue['id'], signal?: AbortSignal): Promise<Issue>
  createIssue(body: IssueCreate): Promise<Issue>
  updateIssue(issueId: Issue['id'], body: IssueUpdate): Promise<Issue>
  deleteIssue(issueId: Issue['id']): Promise<void>
  linkIssues(issueId: Issue['id'], body: IssueLink): Promise<void>
  changeStatus(issueId: number, body: StatusChange): Promise<Issue>
  listComments(issueId: Issue['id']): Promise<Comment[]>
  getComment(issueId: Issue['id'], commentId: Comment['id']): Promise<Comment>
  addComment(issueId: number, body: CommentCreate): Promise<Comment>
  updateComment(issueId: number, commentId: number, body: CommentUpdate): Promise<Comment>
  deleteComment(issueId: number, commentId: number): Promise<void>
}

export class ApiError extends Error {
  constructor(public readonly status: number, detail: string) {
    super(`HTTP ${status} · ${detail}`)
    this.name = 'ApiError'
  }
}

function readError(body: unknown): string | undefined {
  if (typeof body === 'string') return body.trim().slice(0, 350) || undefined
  if (!body || typeof body !== 'object') return
  if ('detail' in body && typeof body.detail === 'string') return body.detail
  if ('detail' in body && Array.isArray(body.detail)) {
    const messages = body.detail.flatMap((item: unknown) =>
      item && typeof item === 'object' && 'msg' in item && typeof item.msg === 'string' ? [item.msg] : [],
    )
    return messages.length ? messages.join(', ') : undefined
  }
  if ('message' in body && typeof body.message === 'string') return body.message
}

interface HttpResult<T> {
  response?: Response
  data?: T
  error?: unknown
}

function expectStatus(result: HttpResult<unknown>, expected: number) {
  const { response, error } = result
  if (!response) {
    throw error instanceof Error ? error : new Error('The API did not return a response.', { cause: error })
  }
  if (response.status === expected) return

  const defaults: Record<number, string> = {
    401: 'Sign in to continue.',
    403: 'You do not have permission to perform this operation.',
    404: 'The record was not found or is unavailable.',
    409: 'This request conflicts with existing data.',
    422: 'The API could not accept these values.',
    501: 'The server does not implement this operation yet.',
    502: 'The proxy could not reach FastAPI.',
  }
  const detail = response.ok
    ? `Unexpected response status. The API contract specifies ${expected}.`
    : readError(error) || defaults[response.status] || response.statusText || 'API error.'
  throw new ApiError(response.status, detail)
}

function readData<T>(result: HttpResult<T>, status = 200): T {
  expectStatus(result, status)
  const data = result.data
  if (data == null || typeof data !== 'object') {
    throw new ApiError(status, 'The server did not return the expected JSON data.')
  }
  return data
}

function readList<T>(result: HttpResult<T[]>): T[] {
  const data = readData(result)
  if (!Array.isArray(data)) throw new ApiError(200, 'The server did not return the expected list.')
  return data
}

function readPage<T>(response: HttpResult<Page<T>>, page: number): Page<T> {
  const result = readData(response)
  if (!Array.isArray(result.items) || result.page !== page || typeof result.hasNext !== 'boolean') {
    throw new ApiError(200, 'The server did not return the expected page.')
  }
  return result
}

async function readPages<T>(getPage: (query: PageRequest) => Promise<Page<T>>): Promise<T[]> {
  const items: T[] = []
  for (let page = 1; ; page += 1) {
    const result = await getPage({ page, pageSize: 100 })
    items.push(...result.items)
    if (!result.hasNext) return items
  }
}

export function createRestApi(baseUrl: string, recheckSession: () => void): TaskSnipperApi {
  const authRoot = new URL(baseUrl.replace(/\/+$/, '') + '/auth/', window.location.href).pathname

  const fetchWithSession: typeof fetch = async (request, init) => {
    try {
      const response = await fetch(request, init)
      const url = new URL(request instanceof Request ? request.url : request, window.location.href)
      if (response.status === 401 && !url.pathname.startsWith(authRoot)) recheckSession()
      return response
    } catch (error) {
      if (error instanceof DOMException && error.name === 'AbortError') throw error
      throw new Error('Could not reach the API. Check the API URL and browser connection settings.', { cause: error })
    }
  }

  const client = createClient({
    baseUrl,
    responseStyle: 'fields',
    credentials: 'include',
    headers: { Accept: 'application/json' },
    fetch: fetchWithSession,
  })

  function connectEvents(endpoint: string) {
    const stream = new EventSource(endpoint, { withCredentials: true })
    stream.addEventListener('error', () => {
      if (stream.readyState === EventSource.CLOSED) recheckSession()
    })
    return stream
  }

  const listReportsPage: TaskSnipperApi['listReportsPage'] = async (organizationId, query, signal) =>
    readPage(await sdk.listOrganizationAnalyticsReports({ client, signal, path: { organizationId }, query }), query.page)
  const listProjectsPage: TaskSnipperApi['listProjectsPage'] = async (organizationId, query, signal) =>
    readPage(await sdk.listProjects({ client, signal, query: { organizationId, ...query } }), query.page)
  const listIssuesPage: TaskSnipperApi['listIssuesPage'] = async (projectId, query, title, signal) =>
    readPage(await sdk.listIssues({ client, signal, query: { projectId, title, ...query } }), query.page)

  return {
    auth: {
      async currentAccount(signal) {
        const response = await sdk.getCurrentAccount({ client, signal })
        return response.response?.status === 401 ? null : readData(response)
      },
      async signIn(body) {
        await traceAction(baseUrl, 'ui.auth.sign_in', async (headers) => {
          expectStatus(await sdk.createAuthSession({ client, body, headers }), 204)
        })
      },
      async signOut() {
        expectStatus(await sdk.deleteCurrentAuthSession({ client }), 204)
      },
      async acceptInvitation(body) {
        return readData(await sdk.acceptOrganizationInvitation({ client, body }))
      },
      async listInvitations(organizationId, signal) {
        return readList(await sdk.listOrganizationInvitations({ client, signal, path: { organizationId } }))
      },
      async createInvitation(organizationId, body) {
        return readData(await sdk.createOrganizationInvitation({ client, path: { organizationId }, body }), 201)
      },
      async revokeInvitation(organizationId, invitationId) {
        expectStatus(await sdk.revokeOrganizationInvitation({ client, path: { organizationId, invitationId } }), 204)
      },
      async revokeMembership(organizationId, userId) {
        expectStatus(await sdk.revokeOrganizationMembership({ client, path: { organizationId, userId } }), 204)
      },
    },
    async getIssueIndexStatus(organizationId, signal) {
      return readData(await sdk.getIssueIndexStatus({ client, signal, path: { organizationId } }))
    },
    assistant: {
      async listSessions(organizationId, query, signal) {
        return readPage(await sdk.listAssistantSessions({ client, signal, path: { organizationId }, query }), query.page)
      },
      async getSession(organizationId, sessionId, signal) {
        return readData(await sdk.getAssistantSession({ client, signal, path: { organizationId, sessionId } }))
      },
      async submitTurn(organizationId, body, key) {
        return readData(await sdk.submitAssistantTurn({
          client, path: { organizationId }, body, headers: { 'Idempotency-Key': key },
        }), 202 satisfies keyof SubmitAssistantTurnResponses)
      },
      async getTurn(path, signal) {
        return readData(await sdk.getAssistantTurn({ client, signal, path }))
      },
      async streamTurn(path, after, signal, receive) {
        let streamError: unknown
        const { stream } = await sdk.subscribeToAssistantTurn({
          client, path, query: { after }, signal, headers: { Accept: 'text/event-stream' },
          fetch: async (request, init) => {
            const response = await fetchWithSession(request, init)
            if (response.status === 401 || response.status === 403 || response.status === 404) {
              expectStatus({ response }, 200)
            }
            return response
          },
          sseDefaultRetryDelay: 800, sseMaxRetryAttempts: 2,
          onSseError: (error) => { streamError = error },
          onSseEvent: (message) => {
            streamError = undefined
            const event = readAssistantEvent(message, path)
            if (event) receive(event)
          },
        })
        for await (const _ of stream) {
          if (signal.aborted) break
        }
        if (!signal.aborted && streamError) throw streamError
      },
    },
    listReportsPage,
    listProjectsPage,
    listIssuesPage,
    async listIngestionSources(provider, pageSize, pageToken, signal) {
      return readData(await sdk.listIngestionSourceOrganizations({ client, signal, path: { provider }, query: { pageSize, pageToken } }))
    },
    async listIngestionProjects(provider, sourceOrganizationId, pageSize, pageToken, signal) {
      return readData(await sdk.listIngestionSourceProjects({
        client, signal, path: { provider, sourceOrganizationId }, query: { pageSize, pageToken },
      }))
    },
    async startIngestion(body, key) {
      return traceAction(baseUrl, 'ui.import.start', async (headers) =>
        readData(await sdk.startIngestionImport({
          client, body, headers: { ...headers, 'Idempotency-Key': key },
        }), 202 satisfies keyof StartIngestionImportResponses),
      )
    },
    async getIngestion(importId, signal) {
      return readData(await sdk.getIngestionImport({ client, signal, path: { importId } }))
    },
    subscribeToIngestion(importId, onMessage) {
      const endpoint = baseUrl.replace(/\/+$/, '') + '/ingestion/imports/' + encodeURIComponent(importId) + '/events'
      const stream = connectEvents(endpoint)
      const eventType = 'ingestion.import.updated'
      stream.addEventListener('ready', () => onMessage({ type: 'ready' }))
      stream.addEventListener('error', () => onMessage({ type: 'disconnected' }))
      stream.addEventListener(eventType, (event: MessageEvent) => {
        const progress = readIngestionProgress(event, eventType, importId)
        if (progress) onMessage({ type: 'progress', progress })
      })
      return () => stream.close()
    },
    subscribeToIssueChanges(organizationId, onMessage) {
      const endpoint = baseUrl.replace(/\/+$/, '') + '/organizations/'
        + encodeURIComponent(organizationId) + '/issues/events'
      const stream = connectEvents(endpoint)
      stream.addEventListener('ready', () => onMessage({ eventType: 'ready' }))
      for (const eventType of issueChangeEvents) {
        stream.addEventListener(eventType, (event: MessageEvent) => {
          const message = readIssueChange(event, eventType, organizationId)
          if (message) onMessage(message)
        })
      }
      return () => stream.close()
    },
    subscribeToReportUpdates(organizationId, refresh) {
      const endpoint = baseUrl.replace(/\/+$/, '') + '/organizations/'
        + encodeURIComponent(organizationId) + '/analytics/events'
      const stream = connectEvents(endpoint)
      const eventType = 'organization.analytics.report.ready'
      stream.addEventListener('ready', () => refresh())
      stream.addEventListener(eventType, (event: MessageEvent) => {
        const data = readOrganizationEvent(event, eventType, organizationId)
        if (data && 'reportId' in data && isEntityId(data.reportId)) refresh(data.reportId)
      })
      return () => stream.close()
    },
    async listReports(organizationId, signal) {
      return readPages((query) => listReportsPage(organizationId, query, signal))
    },
    async getReport(organizationId, reportId, signal) {
      return readData(await sdk.getOrganizationAnalyticsReport({ client, signal, path: { organizationId, reportId } }))
    },
    async createReport(organizationId, body, key) {
      return traceAction(baseUrl, 'ui.analytics.request_report', async (headers) =>
        readData(await sdk.createOrganizationAnalyticsReport({
          client, path: { organizationId }, body, headers: { ...headers, 'Idempotency-Key': key },
        }), 202 satisfies keyof CreateOrganizationAnalyticsReportResponses),
      )
    },
    async listOrganizations() {
      return readPages(async (query) => readPage(await sdk.listOrganizations({ client, query }), query.page))
    },
    async getOrganization(organizationId) {
      return readData(await sdk.getOrganization({ client, path: { organizationId } }))
    },
    async createOrganization(body, key) {
      return readData(await sdk.createOrganization({ client, body, headers: { 'Idempotency-Key': key } }),
        201 satisfies keyof CreateOrganizationResponses)
    },
    async updateOrganization(organizationId, body) {
      return readData(await sdk.updateOrganization({ client, path: { organizationId }, body }))
    },
    async deleteOrganization(organizationId) {
      expectStatus(await sdk.deleteOrganization({ client, path: { organizationId } }), 204 satisfies keyof DeleteOrganizationResponses)
    },
    async findUserByEmail(organizationId, email) {
      return readData(await sdk.findUserByEmail({ client, query: { organizationId, email } }))
    },
    async createUser(body, key) {
      return readData(await sdk.createUser({ client, body, headers: { 'Idempotency-Key': key } }), 201 satisfies keyof CreateUserResponses)
    },
    async listProjects(organizationId, signal) {
      return readPages((query) => listProjectsPage(organizationId, query, signal))
    },
    async getProject(projectId) {
      return readData(await sdk.getProject({ client, path: { projectId } }))
    },
    async createProject(body, key) {
      return readData(await sdk.createProject({ client, body, headers: { 'Idempotency-Key': key } }), 201 satisfies keyof CreateProjectResponses)
    },
    async updateProject(projectId, body) {
      return readData(await sdk.updateProject({ client, path: { projectId }, body }))
    },
    async replaceProject(projectId, body) {
      return readData(await sdk.replaceProject({ client, path: { projectId }, body }))
    },
    async deleteProject(projectId) {
      expectStatus(await sdk.deleteProject({ client, path: { projectId } }), 204 satisfies keyof DeleteProjectResponses)
    },
    async listIssues(projectId, title, signal) {
      return readPages((query) => listIssuesPage(projectId, query, title, signal))
    },
    async getIssue(issueId, signal) {
      return readData(await sdk.getIssue({ client, signal, path: { issueId } }))
    },
    async createIssue(body) {
      return traceAction(baseUrl, 'ui.issue.create', async (headers) =>
        readData(await sdk.createIssue({ client, body, headers }), 201 satisfies keyof CreateIssueResponses),
      )
    },
    async updateIssue(issueId, body) {
      return readData(await sdk.updateIssue({ client, path: { issueId }, body }))
    },
    async deleteIssue(issueId) {
      expectStatus(await sdk.deleteIssue({ client, path: { issueId } }), 204 satisfies keyof DeleteIssueResponses)
    },
    async linkIssues(issueId, body) {
      expectStatus(await sdk.linkIssues({ client, path: { issueId }, body }), 201 satisfies keyof LinkIssuesResponses)
    },
    async changeStatus(issueId, body) {
      return readData(await sdk.changeIssueStatus({ client, path: { issueId }, body }))
    },
    async listComments(issueId) {
      return readList(await sdk.listIssueComments({ client, path: { issueId } }))
    },
    async getComment(issueId, commentId) {
      return readData(await sdk.getIssueComment({ client, path: { issueId, commentId } }))
    },
    async addComment(issueId, body) {
      return readData(await sdk.addIssueComment({ client, path: { issueId }, body }), 201 satisfies keyof AddIssueCommentResponses)
    },
    async updateComment(issueId, commentId, body) {
      return readData(await sdk.updateIssueComment({ client, path: { issueId, commentId }, body }))
    },
    async deleteComment(issueId, commentId) {
      const result = await sdk.deleteIssueComment({ client, path: { issueId, commentId } })
      expectStatus(result, 204 satisfies keyof DeleteIssueCommentResponses)
    },
  }
}
