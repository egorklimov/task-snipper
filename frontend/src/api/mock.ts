import { ApiError } from './client'
import { manualIssueTags } from '../features/issues/tagValues'
import type { IngestionImport, IngestionImportCreate, IngestionProvider, IngestionSourceOrganization, IngestionSourceProject, Page, PageRequest, Comment, Issue, IssueCreate, IssueLink, Organization, Project, Report, TaskSnipperApi, User } from './client'

const storageKey = 'tasksnipper.mock.v3'
export const mockAuthor = 1
export const mockReviewer = 2
export const mockStatuses: Issue['status'][] = ['Open', 'In progress', 'In review', 'Done']

const demoSources: Record<IngestionProvider, IngestionSourceOrganization[]> = {
  jira: [{ id: 'studio', name: 'Studio Jira' }, { id: 'product', name: 'Product Jira' }],
  youtrack: [{ id: 'engineering', name: 'Engineering YouTrack' }, { id: 'support', name: 'Support YouTrack' }],
}

function demoSourceProject(provider: IngestionProvider, source: IngestionSourceOrganization): IngestionSourceProject {
  return { id: source.id + '-workspace', name: source.name + ' · ' + provider }
}

function paginate<T>(items: T[], { page, pageSize }: PageRequest): Page<T> {
  const end = page * pageSize
  return { items: items.slice(end - pageSize, end), page, pageSize, hasNext: end < items.length }
}

const sampleOrganizations: Organization[] = [
  { id: 1, title: 'North Studio' },
  { id: 2, title: 'Contour Labs' },
]

const sampleProjects: Project[] = [
  { id: 1, organizationId: 1, title: 'Platform', description: 'Development and maintenance of the customer platform.',
    allowedTags: ['Access', 'Search', 'Documentation'] },
  { id: 2, organizationId: 1, title: 'Design System', description: 'Components, design tokens, and internal documentation.' },
  { id: 3, organizationId: 1, title: 'Support', description: 'Requests from the team and customers.' },
  { id: 4, organizationId: 2, title: 'Research', description: 'Validate ideas and prototypes.' },
]

const sampleUsers: User[] = [
  { id: mockAuthor, organizationId: 1, name: 'Demo user', email: 'demo@example.com', accountType: 'person' },
  { id: mockReviewer, organizationId: 1, name: 'Anna Sokolova', email: 'anna@example.com', accountType: 'person' },
]

const projectPrefixes: Record<number, string> = { 1: 'PLT', 2: 'DS', 3: 'SUP', 4: 'LAB' }

function mockTagFields(manualTags: string[], automaticTags: string[]) {
  return { manualTags, automaticTags, tags: [...new Set([...manualTags, ...automaticTags])] }
}

// Demo matching only. REST mode displays the worker's tags from the API.
function mockAutomaticTags(project: Project, issue: Pick<Issue, 'title' | 'description'>) {
  const text = (issue.title + '\n' + issue.description).toLowerCase()
  return (project.allowedTags ?? []).filter((tag) => tag.trim() && text.includes(tag.toLowerCase()))
}

function sample(projectId: number, number: number, title: string, description: string, status: string, date: string, manualTags: string[] = [], automaticTags: string[] = []): Issue {
  const shortId = `${projectPrefixes[projectId]}-${number}`
  return {
    id: number, shortId, projectId, title, description, status, ...mockTagFields(manualTags, automaticTags),
    createdAt: `${date}T09:00:00Z`, updatedAt: `${date}T11:30:00Z`,
  }
}

const sampleIssues: Issue[] = [
  sample(1, 108, 'Agree on the access permissions model', 'Document permissions for project members and admins. Check which tasks remain visible after switching organizations.', 'Open', '2026-11-27', ['Permissions'], ['Access']),
  sample(1, 107, 'Add search by task title', 'Add search to the project task list and handle searches with no results.', 'In progress', '2026-11-26', ['UI']),
  sample(1, 106, 'Design the first sign-in flow', 'Help new members choose an organization, open a project, and find their first task.', 'In review', '2026-11-26', ['UI']),
  sample(1, 105, 'Verify task creation', 'Verify that the UI shows the saved task after the API responds.', 'In progress', '2026-11-25', ['API']),
  sample(1, 104, 'Update the local setup guide', 'Document how to start the app, regenerate API types, and connect to the local API.', 'Done', '2026-11-24', ['Docs']),
  sample(1, 103, 'Define the default task sort order', 'Agree on the default sort order for project tasks.', 'Open', '2026-11-23'),
  sample(1, 102, 'Verify keyboard navigation', 'Check focus order in the task list, task details, and comment forms.', 'In review', '2026-11-20', ['UI']),
  sample(1, 101, 'Connect the project directory', 'Load the projects for the selected organization.', 'Done', '2026-11-19', ['API']),
  sample(2, 21, 'Document search field states', 'Cover each search field state in the component documentation.', 'In progress', '2026-11-24', ['UI']),
  sample(3, 12, 'Collect access questions', 'Group requests about project permissions.', 'Open', '2026-11-23'),
  sample(4, 4, 'Test the task grouping prototype', 'Check whether grouping makes in-progress tasks easier to find.', 'Open', '2026-11-25'),
]

const sampleComments: Comment[] = [
  {
    id: 1, issueId: 108, authorId: mockReviewer,
    body: 'Include a project member who belongs to two organizations in the test cases.',
    createdAt: '2026-11-27T11:30:00Z', updatedAt: '2026-11-27T11:30:00Z',
  },
]

type MockReport = Report & { organizationId: Organization['id'] }
type LegacyProjectTotals = Omit<Extract<Report['result'], { reportType: 'project_summary' }>, 'reportType' | 'projects'>
type SavedData = Partial<Omit<MockData, 'reports'>> & {
  reports?: (Omit<MockReport, 'reportType' | 'result'> & {
    reportType?: Report['reportType']
    result?: Report['result'] | LegacyProjectTotals
  })[]
}

interface MockData {
  organizations: Organization[]
  projects: Project[]
  users: User[]
  reports: MockReport[]
  nextReportId: number
  imports: IngestionImport[]
  nextImportId: number
  links: (IssueLink & { issueId: Issue['id'] })[]
  nextOrganizationId: number
  nextProjectId: number
  nextUserId: number
  issues: Issue[]
  issueCreators: Partial<Record<Issue['id'], User['id']>>
  comments: Comment[]
  nextIssueId: number
  nextCommentId: number
}

function readSavedData(): SavedData | undefined {
  try {
    const data = JSON.parse(localStorage.getItem(storageKey) ?? 'null') as SavedData | null
    if (Array.isArray(data?.issues) && Array.isArray(data?.comments)
      && Number.isSafeInteger(data.nextIssueId) && Number.isSafeInteger(data.nextCommentId)) return data
  } catch {
    // The demo also works when browser storage is unavailable.
  }
}

function saveData(data: MockData) {
  try {
    localStorage.setItem(storageKey, JSON.stringify(data))
  } catch {
    // Keep changes in memory if the browser rejects storage writes.
  }
}

function createOnce<Body, Result>() {
  const attempts = new Map<string, { payload: string; result: Result }>()
  return (body: Body, key: string | undefined, create: () => Result): Result => {
    if (!key) return create()
    const payload = JSON.stringify(body)
    const previous = attempts.get(key)
    if (previous && previous.payload !== payload) throw new ApiError(409, 'This key was used with different values.')
    if (previous) return previous.result
    const result = create()
    attempts.set(key, { payload, result })
    return result
  }
}

export function createMockApi(): TaskSnipperApi {
  const stored = readSavedData()
  const data: MockData = {
    organizations: stored?.organizations ?? [...sampleOrganizations],
    projects: stored?.projects ?? [...sampleProjects],
    users: stored?.users ?? [...sampleUsers],
    links: stored?.links ?? [],
    reports: (stored?.reports ?? []).map(({ reportType = 'project_summary', result, ...report }) => ({
      ...report,
      reportType,
      result: result && ('reportType' in result ? result : { ...result, reportType: 'project_summary', projects: [] }),
    })),
    nextReportId: stored?.nextReportId ?? 1,
    imports: stored?.imports ?? [],
    nextImportId: stored?.nextImportId ?? 1,
    issues: stored?.issues ?? [...sampleIssues],
    issueCreators: stored?.issueCreators ?? Object.fromEntries(sampleIssues
      .filter(({ projectId }) => projectId !== 4)
      .map(({ id }) => [id, id % 3 === 0 ? mockReviewer : mockAuthor])),
    comments: stored?.comments ?? [...sampleComments],
    nextOrganizationId: stored?.nextOrganizationId ?? 3,
    nextProjectId: stored?.nextProjectId ?? 5,
    nextUserId: stored?.nextUserId ?? 3,
    nextIssueId: stored?.nextIssueId ?? Math.max(...sampleIssues.map(({ id }) => id)) + 1,
    nextCommentId: stored?.nextCommentId ?? Math.max(...sampleComments.map(({ id }) => id)) + 1,
  }

  const createOrganization = createOnce<Parameters<TaskSnipperApi['createOrganization']>[0], Organization>()
  const createProject = createOnce<Parameters<TaskSnipperApi['createProject']>[0], Project>()
  const createUser = createOnce<Parameters<TaskSnipperApi['createUser']>[0], User>()

  const createReport = createOnce<Parameters<TaskSnipperApi['createReport']>[1] & { organizationId: Organization['id'] },
    Awaited<ReturnType<TaskSnipperApi['createReport']>>>()

  function buildReportResult(report: MockReport, asOf: string): NonNullable<Report['result']> {
    const from = Date.parse(report.filters.createdFrom)
    const before = Date.parse(report.filters.createdBefore)
    const inPeriod = (iso: string) => {
      const date = Date.parse(iso)
      return date >= from && date < before
    }
    const projects = data.projects.filter((project) => project.organizationId === report.organizationId)
    const projectIds = new Set(projects.map(({ id }) => id))
    const organizationIssues = data.issues.filter((issue) => projectIds.has(issue.projectId))
    const issuesInPeriod = organizationIssues.filter((issue) => inPeriod(issue.createdAt))

    if (report.reportType === 'employee_activity') {
      const organizationIssueIds = new Set(organizationIssues.map(({ id }) => id))
      const comments = data.comments.filter((comment) => organizationIssueIds.has(comment.issueId) && inPeriod(comment.createdAt))
      const employees = data.users.filter((user) => user.organizationId === report.organizationId && user.accountType === 'person')
        .map(({ id, name }) => {
          const issuesCreated = issuesInPeriod.filter((issue) => data.issueCreators[issue.id] === id).length
          const issuesCommentedOn = new Set(comments.filter((comment) => comment.authorId === id).map(({ issueId }) => issueId)).size
          return { userId: id, name, issuesCreated, issuesCommentedOn, activityIndex: issuesCreated + issuesCommentedOn }
        }).filter(({ activityIndex }) => activityIndex > 0)
      return { reportType: 'employee_activity', asOf, employees }
    }

    const totals = projects.filter(({ id }) => report.filters.projectIds?.includes(id) ?? true).map(({ id, title }) => {
      const issues = issuesInPeriod.filter((issue) => issue.projectId === id)
      const closedIssueCount = issues.filter(({ status }) => ['closed', 'done'].includes(status.toLowerCase())).length
      return { projectId: id, title, issueCount: issues.length, closedIssueCount }
    })
    return {
      reportType: 'project_summary', asOf, projects: totals,
      issueCount: totals.reduce((sum, project) => sum + project.issueCount, 0),
      closedIssueCount: totals.reduce((sum, project) => sum + project.closedIssueCount, 0),
    }
  }

  function refreshReports(organizationId: Organization['id']) {
    getOrganization(organizationId)
    const reports = data.reports.filter((report) => report.organizationId === organizationId)
    const now = new Date()
    for (const report of reports) {
      if (report.status !== 'queued' || now.getTime() - Date.parse(report.createdAt) < 400) continue
      report.status = 'succeeded'
      report.result = buildReportResult(report, now.toISOString())
      saveData(data)
    }
    return reports
  }

  function getOrganization(id: Organization['id']): Organization {
    const organization = data.organizations.find((item) => item.id === id)
    if (!organization) throw new ApiError(404, 'Organization not found.')
    return organization
  }

  function getProject(id: Project['id']): Project {
    const project = data.projects.find((item) => item.id === id)
    if (!project) throw new ApiError(404, 'Project not found.')
    return project
  }

  function removeIssues(ids: ReadonlySet<Issue['id']>) {
    data.issues = data.issues.filter((issue) => !ids.has(issue.id))
    ids.forEach((id) => delete data.issueCreators[id])
    data.comments = data.comments.filter((comment) => !ids.has(comment.issueId))
    data.links = data.links.filter((link) => !ids.has(link.issueId) && !ids.has(link.targetIssueId))
  }

  function removeProjects(ids: ReadonlySet<Project['id']>) {
    data.projects = data.projects.filter((project) => !ids.has(project.id))
    removeIssues(new Set(data.issues.filter((issue) => ids.has(issue.projectId)).map(({ id }) => id)))
  }

  function getIssue(issueId: number): Issue {
    const issue = data.issues.find((candidate) => candidate.id === issueId)
    if (!issue) throw new ApiError(404, 'Task not found.')
    return issue
  }

  function findCommentIndex(issueId: number, commentId: number) {
    getIssue(issueId)
    const index = data.comments.findIndex((comment) => comment.id === commentId && comment.issueId === issueId)
    if (index === -1) throw new ApiError(404, 'Comment not found.')
    return index
  }

  function makeIssue(body: IssueCreate): Issue {
    const project = getProject(body.projectId)
    const prefix = projectPrefixes[project.id] ?? `P${project.id}`
    const numbers = data.issues
      .filter((issue) => issue.projectId === body.projectId)
      .map((issue) => Number(issue.shortId.split('-').at(-1)))
    const shortId = `${prefix}-${Math.max(0, ...numbers) + 1}`
    const now = new Date().toISOString()
    return { ...body, ...mockTagFields(body.tags ?? [], mockAutomaticTags(project, body)),
      id: data.nextIssueId++, shortId, status: mockStatuses[0], createdAt: now, updatedAt: now }
  }

  function issueMatches(projectId: Project['id'], title = '') {
    return data.issues.filter((issue) =>
      issue.projectId === projectId && issue.title.toLowerCase().includes(title.toLowerCase()))
  }

  function reportSummaries(organizationId: Organization['id']) {
    return refreshReports(organizationId).map(({ reportId, reportType, status, createdAt, filters }) => ({ reportId, reportType, status, createdAt, filters }))
  }

  const acceptImport = createOnce<IngestionImportCreate, Pick<IngestionImport, 'importId'>>()

  function finishDemoImport(record: IngestionImport) {
    const source = demoSources[record.source.provider].find(({ id }) => id === record.source.organizationId)
    const organization = record.destination.type === 'existing' ? data.organizations.find(({ id }) => id === record.organizationId) : undefined
    record.updatedAt = new Date().toISOString()
    record.phase = 'finished'
    if (!source || (record.destination.type === 'existing' && !organization)) {
      record.status = 'failed'
      record.failureReason = 'The source or destination organization is unavailable.'
      saveData(data)
      return
    }

    const destination = organization ?? {
      id: data.nextOrganizationId++,
      title: record.destination.type === 'create' ? record.destination.name ?? source.name : source.name,
    }
    if (!organization) data.organizations.push(destination)

    const email = record.source.provider + '.' + source.id + '@example.com'
    let user = data.users.find((item) => item.organizationId === destination.id && item.email === email)
    if (!user) {
      user = { id: data.nextUserId++, organizationId: destination.id, email, name: 'Demo member', accountType: 'person' }
      data.users.push(user)
    }
    const sourceProject = demoSourceProject(record.source.provider, source)
    const mapping = record.destination.type === 'existing' ? record.destination.projectMappings?.[0] : undefined
    let project = data.projects.find((item) => item.organizationId === destination.id &&
      (mapping ? item.id === mapping.targetProjectId : item.title === sourceProject.name))
    if (mapping && !project) {
      record.status = 'failed'
      record.failureReason = 'The mapped project is unavailable.'
      saveData(data)
      return
    }
    if (!project) {
      project = { id: data.nextProjectId++, organizationId: destination.id, title: sourceProject.name, description: '' }
      data.projects.push(project)
    }
    const projectId = project.id
    const creatorId = user.id
    const title = 'Review the imported workspace'
    if (!data.issues.some((issue) => issue.projectId === projectId && issue.title === title && data.issueCreators[issue.id] === creatorId)) {
      const issue = makeIssue({ projectId, title, description: 'Imported demo task.' })
      data.issues.push(issue)
      data.issueCreators[issue.id] = creatorId
    }
    record.organizationId = destination.id
    record.sourceOrganizationName = source.name
    record.destinationOrganizationName = destination.title
    record.status = 'succeeded'
    record.counts = { users: 1, projects: 1, issues: 1, issueProjectsCompleted: 1 }
    saveData(data)
  }

  return {
    async listIngestionSources(provider, pageSize, pageToken) {
      const index = Number(pageToken ?? 0)
      const sources = demoSources[provider]
      const end = index + pageSize
      return { items: sources.slice(index, end), ...(end < sources.length && { nextPageToken: String(end) }) }
    },
    async listIngestionProjects(provider, sourceOrganizationId) {
      const source = demoSources[provider].find(({ id }) => id === sourceOrganizationId)
      if (!source) throw new ApiError(404, 'Source organization is unavailable.')
      return { items: [demoSourceProject(provider, source)] }
    },
    async startIngestion(body, key) {
      return acceptImport(body, key, () => {
        const source = demoSources[body.source.provider].find(({ id }) => id === body.source.organizationId)
        if (!source) throw new ApiError(422, 'Source organization is unavailable.')
        const organizationId = body.destination.type === 'existing' ? getOrganization(body.destination.organizationId).id : undefined
        const mappings = body.destination.type === 'existing' ? body.destination.projectMappings ?? [] : []
        const sourceProjectId = demoSourceProject(body.source.provider, source).id
        if (mappings.length > 1 || mappings.some((item) => item.sourceProjectId !== sourceProjectId ||
          !data.projects.some((project) => project.id === item.targetProjectId && project.organizationId === organizationId))) {
          throw new ApiError(422, 'Invalid project mapping.')
        }
        const importId = data.nextImportId++
        const createdAt = new Date().toISOString()
        data.imports.push({
          ...body, importId, organizationId, status: 'queued', phase: 'queued',
          counts: { users: 0, projects: 0, issues: 0, issueProjectsCompleted: 0 }, createdAt, updatedAt: createdAt,
        })
        saveData(data)
        return { importId }
      })
    },
    async getIngestion(importId) {
      const record = data.imports.find((item) => item.importId === importId)
      if (!record) throw new ApiError(404, 'Import not found.')
      if (record.status === 'queued' || record.status === 'running') {
        const elapsed = Date.now() - Date.parse(record.createdAt)
        if (elapsed >= 2600) finishDemoImport(record)
        else if (elapsed >= 500) return { ...record, status: 'running', phase: 'projects' }
      }
      return { ...record }
    },
    async listReports(organizationId) { return reportSummaries(organizationId) },
    async listReportsPage(organizationId, query) { return paginate(reportSummaries(organizationId), query) },
    async getReport(workspaceId, id) {
      const report = refreshReports(workspaceId).find((item) => item.reportId === id)
      if (!report) throw new ApiError(404, 'Report not found.')
      const { organizationId: _organizationId, ...details } = report
      return details
    },
    async createReport(organizationId, filters, key) {
      const reportType = filters.reportType ?? 'project_summary'
      const normalizedFilters = { ...filters, reportType }
      return createReport({ organizationId, ...normalizedFilters }, key, () => {
        getOrganization(organizationId)
        if (!(Date.parse(filters.createdFrom) < Date.parse(filters.createdBefore))) throw new ApiError(422, 'Invalid date range.')
        if (reportType === 'employee_activity' && filters.projectIds !== undefined) throw new ApiError(422, 'Employee activity covers the entire organization.')
        for (const id of filters.projectIds ?? []) {
          if (getProject(id).organizationId !== organizationId) throw new ApiError(404, 'Project not found in this organization.')
        }
        const reportId = data.nextReportId++
        data.reports.unshift({ organizationId, reportId, reportType, filters: normalizedFilters, status: 'queued', createdAt: new Date().toISOString() })
        saveData(data)
        return { reportId }
      })
    },
    async listOrganizations() { return data.organizations },
    async getOrganization(id) { return getOrganization(id) },
    async createOrganization(body, key) {
      return createOrganization(body, key, () => {
        const item = { ...body, id: data.nextOrganizationId++ }
        data.organizations.push(item)
        saveData(data)
        return item
      })
    },
    async updateOrganization(id, body) {
      const current = getOrganization(id)
      const item = { ...current, ...body }
      data.organizations[data.organizations.indexOf(current)] = item
      saveData(data)
      return item
    },
    async deleteOrganization(id) {
      getOrganization(id)
      data.organizations = data.organizations.filter((item) => item.id !== id)
      removeProjects(new Set(data.projects.filter((project) => project.organizationId === id).map(({ id }) => id)))
      data.users = data.users.filter((user) => user.organizationId !== id)
      data.reports = data.reports.filter((report) => report.organizationId !== id)
      saveData(data)
    },
    async findUserByEmail(organizationId, email) {
      const user = data.users.find((item) => item.organizationId === organizationId && item.email.toLowerCase() === email.toLowerCase())
      if (!user) throw new ApiError(404, 'User not found.')
      return user
    },
    async createUser(body, key) {
      return createUser(body, key, () => {
        getOrganization(body.organizationId)
        if (data.users.some((user) => user.organizationId === body.organizationId && user.email.toLowerCase() === body.email.toLowerCase())) {
          throw new ApiError(409, 'A user with this email already exists in the organization.')
        }
        const item = { ...body, id: data.nextUserId++ }
        data.users.push(item)
        saveData(data)
        return item
      })
    },
    async listProjects(organizationId) {
      return data.projects.filter((project) => project.organizationId === organizationId)
    },
    async listProjectsPage(organizationId, query) {
      return paginate(data.projects.filter((project) => project.organizationId === organizationId), query)
    },
    async getProject(id) { return getProject(id) },
    async createProject(body, key) {
      return createProject(body, key, () => {
        getOrganization(body.organizationId)
        const item = { ...body, id: data.nextProjectId++ }
        data.projects.push(item)
        saveData(data)
        return item
      })
    },
    async updateProject(id, body) {
      const current = getProject(id)
      const item = { ...current, ...body }
      data.projects[data.projects.indexOf(current)] = item
      saveData(data)
      return item
    },
    async replaceProject(id, body) {
      const current = getProject(id)
      const item = { id, organizationId: current.organizationId, ...body }
      data.projects[data.projects.indexOf(current)] = item
      saveData(data)
      return item
    },
    async deleteProject(id) {
      getProject(id)
      removeProjects(new Set([id]))
      saveData(data)
    },
    async listIssues(projectId, title) { return issueMatches(projectId, title) },
    async listIssuesPage(projectId, query, title) { return paginate(issueMatches(projectId, title), query) },
    async getIssue(issueId) { return getIssue(issueId) },
    async createIssue(body) {
      const issue = makeIssue(body)
      data.issues.unshift(issue)
      const { organizationId } = getProject(issue.projectId)
      const creator = data.users.find((user) => user.organizationId === organizationId && user.accountType === 'person')
      if (creator) data.issueCreators[issue.id] = creator.id
      saveData(data)
      return issue
    },
    async updateIssue(issueId, body) {
      const issue = getIssue(issueId)
      const nextText = { title: body.title ?? issue.title, description: body.description ?? issue.description }
      const textChanged = nextText.title !== issue.title || nextText.description !== issue.description
      const automatic = textChanged ? mockAutomaticTags(getProject(issue.projectId), nextText) : issue.automaticTags ?? []
      const next = { ...issue, ...nextText, ...mockTagFields(body.tags ?? manualIssueTags(issue), automatic), updatedAt: new Date().toISOString() }
      data.issues[data.issues.indexOf(issue)] = next
      saveData(data)
      return next
    },
    async deleteIssue(issueId) {
      getIssue(issueId)
      removeIssues(new Set([issueId]))
      saveData(data)
    },
    async linkIssues(issueId, body) {
      getIssue(issueId)
      getIssue(body.targetIssueId)
      const duplicate = data.links.some((link) =>
        link.issueId === issueId && link.targetIssueId === body.targetIssueId && link.linkType === body.linkType)
      if (issueId === body.targetIssueId || duplicate) throw new ApiError(422, 'Invalid or duplicate task link.')
      data.links.push({ issueId, ...body })
      saveData(data)
    },
    async changeStatus(issueId, body) {
      const issue = getIssue(issueId)
      const next = { ...issue, ...body, updatedAt: new Date().toISOString() }
      data.issues[data.issues.indexOf(issue)] = next
      saveData(data)
      return next
    },
    async listComments(issueId) {
      getIssue(issueId)
      return data.comments.filter((comment) => comment.issueId === issueId)
    },
    async getComment(issueId, commentId) {
      return data.comments[findCommentIndex(issueId, commentId)]
    },
    async addComment(issueId, { body }) {
      getIssue(issueId)
      const now = new Date().toISOString()
      const comment = { id: data.nextCommentId++, issueId, body, authorId: mockAuthor, createdAt: now, updatedAt: now }
      data.comments.push(comment)
      saveData(data)
      return comment
    },
    async updateComment(issueId, commentId, { body }) {
      const index = findCommentIndex(issueId, commentId)
      const comment = { ...data.comments[index], body, updatedAt: new Date().toISOString() }
      data.comments[index] = comment
      saveData(data)
      return comment
    },
    async deleteComment(issueId, commentId) {
      data.comments.splice(findCommentIndex(issueId, commentId), 1)
      saveData(data)
    },
  }
}
