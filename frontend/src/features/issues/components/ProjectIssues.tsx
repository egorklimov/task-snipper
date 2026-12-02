import { Copy, t } from '../../../i18n'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ChevronLeft, Pencil, Plus, Search } from 'lucide-react'
import { useEffect, useId, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import type { Issue, IssueCreate, Project, TaskSnipperApi } from '../../../api/client'
import { mockStatuses } from '../../../api/mock'
import { IssueDetails } from './IssueDetails'
import { TaskFields } from './IssueActions'
import type { TaskFieldsValue } from './IssueActions'
import { IssueTags } from './IssueTags'
import { tagValues } from '../tagValues'
import { issueHref, settingsHref } from '../../../shared/routing/workspaceLocation'
import { DateText, EmptyState, ErrorState, LoadingRows, Modal, PageNavigation, RefreshButton, StatusLabel, iconButton, primaryButton, statusText, taskCount, textButton } from '../../../shared/ui/ui'

interface ProjectIssuesProps {
  api: TaskSnipperApi
  scope: string
  mode: 'mock' | 'api'
  project: Project
  allProjectsHref: string
  issueShortId?: Issue['shortId']
  onCloseIssue: () => void
}

const pageSize = 25

export function ProjectIssues({ api, scope, mode, project, allProjectsHref, issueShortId, onCloseIssue }: ProjectIssuesProps) {
  const [search, setSearch] = useState('')
  const [term, setTerm] = useState('')
  const [status, setStatus] = useState<string | null>(null)
  const [creating, setCreating] = useState(false)
  const [page, setPage] = useState(1)
  const [showStatusOptions, setShowStatusOptions] = useState(mode === 'mock')
  const heading = useRef<HTMLHeadingElement>(null)
  const detailsId = useId()
  const inspector = useRef<HTMLDivElement>(null)
  const client = useQueryClient()
  const listKey = [scope, 'issues', project.id]
  const pageQuery = useQuery({
    queryKey: [...listKey, page, term],
    queryFn: ({ signal }) => api.listIssuesPage(project.id, { page, pageSize }, term || undefined, signal),
    enabled: status === null,
  })
  // Status isn't a REST filter. Load the complete matching set only when using the status picker or filter.
  const all = useQuery({
    queryKey: [...listKey, 'all'],
    queryFn: ({ signal }) => api.listIssues(project.id, undefined, signal),
    enabled: showStatusOptions,
  })
  const matching = useQuery({
    queryKey: [...listKey, 'all', term],
    queryFn: ({ signal }) => api.listIssues(project.id, term, signal),
    enabled: status !== null && Boolean(term),
  })
  const results = status === null ? pageQuery : term ? matching : all

  useEffect(() => {
    heading.current?.focus({ preventScroll: true })
  }, [])

  useEffect(() => {
    const timeout = window.setTimeout(() => {
      setTerm(search.trim())
      setPage(1)
    }, 250)
    return () => window.clearTimeout(timeout)
  }, [search])

  const seenStatuses = new Set((all.data ?? pageQuery.data?.items ?? []).map((issue) => issue.status))
  if (status !== null) seenStatuses.add(status)
  const availableStatuses = [...seenStatuses].sort((left, right) => left.localeCompare(right, 'en'))
  const orderedStatuses = mode === 'mock'
    ? [...mockStatuses.filter((value) => seenStatuses.has(value)), ...availableStatuses.filter((value) => !mockStatuses.includes(value))]
    : availableStatuses
  const filtered = status === null ? [] : ((term ? matching.data : all.data) ?? []).filter((issue) => status === issue.status)
  const visible = status === null ? pageQuery.data?.items ?? [] : filtered.slice((page - 1) * pageSize, page * pageSize)
  const hasNext = status === null ? Boolean(pageQuery.data?.hasNext) : filtered.length > page * pageSize

  useEffect(() => {
    if (page > 1 && results.isSuccess && visible.length === 0 && !hasNext) setPage(page - 1)
  }, [hasNext, page, results.isSuccess, visible.length])

  const knownIssue = visible.find((issue) => issue.shortId === issueShortId)
    ?? all.data?.find((issue) => issue.shortId === issueShortId)
  const issueLookup = useQuery({
    queryKey: [...listKey, 'short-id', issueShortId],
    enabled: issueShortId !== undefined && !knownIssue && !results.isPending,
    queryFn: async ({ signal }) => {
      for (let page = 1; ; page += 1) {
        const response = await api.listIssuesPage(project.id, { page, pageSize: 100 }, undefined, signal)
        const found = response.items.find((issue) => issue.shortId === issueShortId)
        if (found) return found.id
        if (!response.hasNext) return null
      }
    },
  })
  const selectedId = knownIssue?.id ?? issueLookup.data ?? undefined
  const showingIssue = issueShortId !== undefined
  useEffect(() => {
    if (issueShortId !== undefined) inspector.current?.focus()
  }, [issueShortId])

  function clearIssue() {
    if (showingIssue) onCloseIssue()
  }

  function closeIssue() {
    const linkId = detailsId + '-task-' + selectedId
    clearIssue()
    window.requestAnimationFrame(() => document.getElementById(linkId)?.focus())
  }

  function refresh() {
    void client.invalidateQueries({ queryKey: listKey })
  }

  function clearFilters() {
    setSearch('')
    setTerm('')
    setStatus(null)
    clearIssue()
    setPage(1)
  }

  function changePage(next: number) {
    clearIssue()
    setPage(next)
    heading.current?.scrollIntoView()
  }

  return (
    <>
      <a href={allProjectsHref} className="mb-3 inline-flex min-h-9 items-center gap-1 rounded-md px-2 text-sm font-medium text-accent hover:bg-wash">
        <ChevronLeft size={16} aria-hidden />{" " + t(Copy.Issues.AllProjects)}</a>
      <header className="page-heading">
        <div className="min-w-0">
          <h1 ref={heading} tabIndex={-1} className="wrap-anywhere">{project.title}</h1>
          {project.description && <p className="mt-1.5 max-w-[64ch] text-muted wrap-anywhere">{project.description}</p>}
        </div>
        <div className="mt-1 flex items-center gap-1.5">
          <a href={settingsHref(project.organizationId, 'project', project.id)} className={iconButton} aria-label={t(Copy.Issues.EditProject)} title={t(Copy.Issues.EditProject)}>
            <Pencil size={17} aria-hidden />
          </a>
          {(visible.length !== 0 || page > 1 || term || status !== null || results.isError) && <button type="button" className={primaryButton} onClick={() => setCreating(true)}>
            <Plus size={16} aria-hidden />{" " + t(Copy.Issues.NewTask)}</button>}
        </div>
      </header>

      <div className={'grid items-start gap-3' + (showingIssue ? ' lg:grid-cols-[minmax(0,1fr)_minmax(23rem,.88fr)]' : '')}>
        <section aria-label={t(Copy.Issues.ProjectTasks)} className={'panel min-w-0 rounded-xl border border-line' + (showingIssue ? ' hidden lg:block' : '')}>
          <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 rounded-t-xl border-b border-line bg-detail px-3 py-2">
            <div className="flex min-w-0 items-center gap-2.5">
              <label className="flex min-w-0 items-center gap-1.5 font-medium">{t(Copy.Issues.Status)}<select aria-label={t(Copy.Issues.FilterByStatus)} className="min-h-9 min-w-0 max-w-40 truncate rounded-md border border-line bg-surface px-2 font-normal hover:bg-wash" value={status === null ? '' : `status:${status}`}
                  onFocus={() => setShowStatusOptions(true)}
                  onPointerDown={() => setShowStatusOptions(true)}
                  onChange={(event) => {
                    const value = event.currentTarget.value
                    setShowStatusOptions(true)
                    setStatus(value ? value.slice('status:'.length) : null)
                    clearIssue()
                    setPage(1)
                  }}>
                  <option value="">{t(Copy.Issues.AllTasks)}</option>
                  {orderedStatuses.map((value) => <option key={value} value={`status:${value}`}>{statusText(value)}</option>)}
                </select>
              </label>
              {results.data && page === 1 && !hasNext && <span aria-live="polite" className="text-xs whitespace-nowrap text-muted tabular-nums">{taskCount(visible.length)}</span>}
            </div>

            <div className="flex w-full min-w-0 items-center gap-1 sm:w-auto">
              <label className="flex min-w-0 flex-1 items-center gap-2 rounded-lg border border-line bg-surface px-2.5 text-muted focus-within:border-accent sm:flex-initial">
                <Search size={16} className="shrink-0" aria-hidden />
                <input aria-label={t(Copy.Issues.SearchByTaskTitle)} type="search" placeholder={t(Copy.Issues.SearchTasks)} value={search}
                  onChange={(event) => { setSearch(event.currentTarget.value); clearIssue() }}
                  className="min-h-8 w-full min-w-0 bg-transparent py-1.5 text-ink outline-none! placeholder:text-muted sm:w-40" />
              </label>
              <RefreshButton label={t(Copy.Issues.RefreshTasks)} refreshing={results.isFetching} onClick={refresh} />
            </div>
          </div>

          {results.isError && <ErrorState error={results.error} retry={() => void results.refetch()} />}
          {showStatusOptions && status === null && all.isError && <ErrorState error={all.error} retry={() => void all.refetch()} />}
          {results.isPending ? <div className="px-3"><LoadingRows /></div>
            : visible.length ? (
              <table className="w-full table-fixed text-left">
                <thead className="border-b border-line text-xs text-muted">
                  <tr>
                    <th scope="col" className="w-20 py-2 pr-1 pl-3 font-semibold sm:w-24">{t(Copy.Issues.Key)}</th>
                    <th scope="col" className="px-1 py-2 font-semibold sm:px-2">{t(Copy.Issues.Task)}</th>
                    <th scope="col" className="w-24 px-1 py-2 font-semibold sm:w-36 sm:px-2">{t(Copy.Issues.Status)}</th>
                    {!showingIssue && <th scope="col" className="hidden w-24 py-2 pr-3 text-right font-semibold sm:table-cell">{t(Copy.Issues.Updated)}</th>}
                  </tr>
                </thead>
                <tbody>
                  {visible.map((issue) => {
                    const selected = issueShortId === issue.shortId
                    return (
                      <tr key={issue.id} className={'border-b border-line last:border-b-0 ' + (selected ? 'bg-selected' : 'hover:bg-detail')}>
                        <td className="py-2 pr-1 pl-3 text-xs text-muted tabular-nums wrap-anywhere">{issue.shortId}</td>
                        <td className="px-1 py-2 sm:px-2">
                          <div className="flex flex-wrap items-baseline gap-x-2.5">
                            <a id={detailsId + '-task-' + issue.id} href={issueHref(project.organizationId, project.id, issue.shortId)}
                              aria-current={selected ? 'page' : undefined} aria-controls={selected ? detailsId : undefined}
                              className="inline-flex min-h-8 min-w-0 items-center text-left font-medium wrap-anywhere underline-offset-4 hover:text-accent hover:underline">
                              {issue.title}
                            </a>
                            <IssueTags issue={issue} compact />
                          </div>
                        </td>
                        <td className="px-1 py-2 sm:px-2"><StatusLabel status={issue.status} /></td>
                        {!showingIssue && <td className="hidden py-2 pr-3 text-right text-xs whitespace-nowrap text-muted tabular-nums sm:table-cell">
                          <DateText iso={issue.updatedAt} />
                        </td>}
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            ) : page === 1 && !results.isError && (term || status !== null
              ? <EmptyState title={t(Copy.Issues.NoMatchingTasks)} description={t(Copy.Issues.TryADifferentSearchOrClearThe)}
                action={<button type="button" className={textButton} onClick={clearFilters}>{t(Copy.Issues.ClearFilters)}</button>} />
              : <EmptyState title={t(Copy.Issues.NoTasksInThisProjectYet)} description={t(Copy.Issues.CreateTheFirstTaskToStartTracking)}
                action={<button type="button" className={primaryButton} onClick={() => setCreating(true)}><Plus size={16} aria-hidden />{" " + t(Copy.Issues.CreateTask)}</button>} />)}
          <PageNavigation label={t(Copy.Issues.TaskPages)} page={page} hasNext={hasNext} onPage={changePage} />
        </section>
        {issueShortId !== undefined && <div ref={inspector} id={detailsId} tabIndex={-1} role="region" aria-label={t(Copy.Issues.TaskInspector)}
          className="panel min-w-0 rounded-xl border border-line p-4 sm:p-5">
          {selectedId !== undefined ? <IssueDetails key={selectedId} api={api} scope={scope} mode={mode} projectId={project.id}
            issueId={selectedId} statuses={orderedStatuses} expectedShortId={issueShortId}
            issueHref={issueHref(project.organizationId, project.id, issueShortId)}
            autoTaggingConfigured={Boolean(project.allowedTags?.length)} onOpenStatuses={() => setShowStatusOptions(true)}
            statusOptionsLoading={showStatusOptions && all.isPending}
            onClose={closeIssue} onStatusChanged={(updated) => {
              if (status !== null && status !== updated) {
                setStatus(null)
                setPage(1)
              }
            }} /> : issueLookup.isPending ? <LoadingRows count={2} />
            : <EmptyState title={issueLookup.isError ? t(Copy.Issues.CouldNotOpenTask) : t(Copy.Issues.TaskNotFound2)} description={issueShortId}
              action={<>
                <button type="button" className={textButton} onClick={closeIssue}>{t(Copy.Issues.BackToTasks)}</button>
                {issueLookup.isError && <button type="button" className={textButton} onClick={() => void issueLookup.refetch()}>{t(Copy.Issues.Retry)}</button>}
              </>} />}
        </div>}
      </div>

      <Modal open={creating} onClose={() => setCreating(false)} title={t(Copy.Issues.NewTask)}>
        <CreateIssueForm api={api} project={project} onCreated={() => {
          setCreating(false)
          clearFilters()
          refresh()
        }} />
      </Modal>
    </>
  )
}

function CreateIssueForm({ api, project, onCreated }: {
  api: TaskSnipperApi
  project: Project
  onCreated: () => void
}) {
  const [values, setValues] = useState<TaskFieldsValue>({ title: '', description: '', tags: { tags: [], input: '' } })
  const create = useMutation({ mutationFn: (body: IssueCreate) => api.createIssue(body), onSuccess: onCreated })

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (create.isPending || !values.title.trim()) return
    const tags = tagValues(values.tags)
    create.mutate({
      projectId: project.id, title: values.title.trim(), description: values.description.trim(),
      ...(tags.length && { tags }),
    })
  }

  return (
    <form onSubmit={submit} className="grid gap-4">
      <p className="text-sm text-muted wrap-anywhere">{project.title}</p>
      <TaskFields values={values} onChange={setValues} />
      {create.isError && <ErrorState error={create.error} />}
      <button type="submit" className={primaryButton + ' justify-self-end'} disabled={create.isPending || !values.title.trim()}>
        {create.isPending ? t(Copy.Issues.Creating) : t(Copy.Issues.CreateTask)}
      </button>
    </form>
  )
}
