import { Copy, t } from '../../../i18n'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Eye, Pencil, Trash2 } from 'lucide-react'
import { useState } from 'react'
import type { FormEvent } from 'react'
import type { Comment, Issue, TaskSnipperApi } from '../../../api/client'
import { mockAuthor, mockReviewer } from '../../../api/mock'
import { DateText, ErrorState, LoadingRows, Modal, RefreshButton, fieldControl, iconButton, primaryButton, secondaryButton } from '../../../shared/ui/ui'

export function Comments({ api, scope, mode, issueId }: { api: TaskSnipperApi; scope: string; mode: 'mock' | 'api'; issueId: number }) {
  const client = useQueryClient()
  const key = [scope, 'comments', issueId]
  const query = useQuery({ queryKey: key, queryFn: () => api.listComments(issueId), refetchOnMount: 'always' })
  const [body, setBody] = useState('')
  const [viewing, setViewing] = useState<Comment['id'] | null>(null)

  const add = useMutation({
    mutationFn: (text: string) => api.addComment(issueId, { body: text }),
    onSuccess: () => {
      setBody('')
      void client.invalidateQueries({ queryKey: key })
    },
  })

  async function updateList(id: number, updated?: Comment) {
    await client.cancelQueries({ queryKey: key })
    client.setQueryData<Comment[]>(key, (items) => items?.flatMap((item) => item.id === id ? (updated ? [updated] : []) : [item]))
    void client.invalidateQueries({ queryKey: key })
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (body.trim() && !add.isPending) add.mutate(body.trim())
  }

  return (
    <section aria-labelledby="comments-heading">
      <div className="flex min-h-8 items-center justify-between">
        <h3 id="comments-heading" className="font-semibold">{t(Copy.Issues.Comments) + " "}{query.data && <span className="font-normal text-muted">({query.data.length})</span>}</h3>
        <RefreshButton label={t(Copy.Issues.RefreshComments)} refreshing={query.isFetching} onClick={() => void query.refetch()} />
      </div>
      {query.isError && <ErrorState error={query.error} retry={() => void query.refetch()} />}
      {query.isPending && <LoadingRows count={2} />}
      {query.data?.length === 0 && <p className="border-t border-line pt-2 text-sm text-muted">{t(Copy.Issues.NoCommentsYet)}</p>}
      {query.data?.map((comment) => (
        <CommentItem key={comment.id} comment={comment} api={api} mode={mode} onView={() => setViewing(comment.id)}
          onChanged={(updated) => updateList(comment.id, updated)} />
      ))}
      <form className="mt-3 grid gap-2" onSubmit={submit}>
        <label className="grid">
          <span className="sr-only">{t(Copy.Issues.NewComment)}</span>
          <textarea className={fieldControl} rows={2} placeholder={t(Copy.Issues.WriteAComment)} value={body}
            onChange={(event) => setBody(event.currentTarget.value)} disabled={add.isPending} required />
        </label>
        {add.isError && <ErrorState error={add.error} />}
        <button type="submit" className={primaryButton + ' justify-self-start'} disabled={add.isPending || !body.trim()}>
          {add.isPending ? t(Copy.Issues.Posting) : t(Copy.Issues.PostComment)}
        </button>
      </form>
      <Modal open={viewing !== null} title={t(Copy.Issues.CommentDetails)} onClose={() => setViewing(null)}>
        {viewing !== null && <CommentDetails api={api} scope={scope} mode={mode} issueId={issueId} commentId={viewing} />}
      </Modal>
    </section>
  )
}

function CommentItem({ comment, api, mode, onView, onChanged }: {
  comment: Comment
  api: TaskSnipperApi
  mode: 'mock' | 'api'
  onView: () => void
  onChanged: (comment?: Comment) => Promise<void>
}) {
  const [action, setAction] = useState<'edit' | 'delete' | null>(null)
  const [body, setBody] = useState(comment.body)
  const author = commentAuthor(comment, mode)
  const update = useMutation({
    mutationFn: (text: string) => api.updateComment(comment.issueId, comment.id, { body: text }),
    onSuccess: async (updated) => { await onChanged(updated); setAction(null) },
  })
  const remove = useMutation({
    mutationFn: () => api.deleteComment(comment.issueId, comment.id),
    onSuccess: () => onChanged(),
  })

  return (
    <article className="border-t border-line py-2">
      <div className="flex items-center justify-between gap-2">
        <div className="flex min-w-0 flex-wrap items-baseline gap-x-2 gap-y-0.5">
          <strong className="font-semibold wrap-anywhere">{author}</strong>
          <span className="text-xs text-muted"><DateText iso={comment.createdAt} full /></span>
        </div>
        <div className="flex shrink-0 items-center">
          <button type="button" className={iconButton} aria-label={t(Copy.Issues.ViewComment)} title={t(Copy.Issues.ViewComment)} onClick={onView}>
            <Eye size={14} aria-hidden />
          </button>
          <button type="button" className={iconButton} aria-label={t(Copy.Issues.EditComment)} title={t(Copy.Issues.EditComment)}
            disabled={action !== null} onClick={() => { update.reset(); setBody(comment.body); setAction('edit') }}>
            <Pencil size={14} aria-hidden />
          </button>
          <button type="button" className={iconButton} aria-label={t(Copy.Issues.DeleteComment)} title={t(Copy.Issues.DeleteComment)}
            disabled={action !== null} onClick={() => { remove.reset(); setAction('delete') }}>
            <Trash2 size={14} aria-hidden />
          </button>
        </div>
      </div>
      {action === 'edit' ? (
        <form className="grid gap-2" onSubmit={(event) => {
          event.preventDefault()
          if (!update.isPending && body.trim() && body.trim() !== comment.body) update.mutate(body.trim())
        }}>
          <label className="grid gap-1.5 font-medium">{t(Copy.Issues.CommentText)}<textarea className={fieldControl} value={body} onChange={(event) => setBody(event.currentTarget.value)}
              disabled={update.isPending} rows={2} required />
          </label>
          {update.isError && <ErrorState error={update.error} />}
          <div className="flex flex-wrap justify-end gap-2">
            <button type="button" className={secondaryButton} disabled={update.isPending} onClick={() => setAction(null)}>{t(Copy.Issues.Cancel)}</button>
            <button type="submit" className={primaryButton} disabled={update.isPending || !body.trim() || body.trim() === comment.body}>
              {update.isPending ? t(Copy.Issues.Saving) : t(Copy.Issues.SaveComment)}
            </button>
          </div>
        </form>
      ) : <p className="whitespace-pre-wrap text-muted wrap-anywhere">{comment.body}</p>}
      {action === 'delete' && <div className="mt-2 grid gap-2">
        <p>{t(Copy.Issues.DeleteThisComment)}</p>
        {remove.isError && <ErrorState error={remove.error} />}
        <div className="flex flex-wrap justify-end gap-2">
          <button type="button" className={secondaryButton} disabled={remove.isPending} onClick={() => setAction(null)}>{t(Copy.Issues.Cancel)}</button>
          <button type="button" className="min-h-9 rounded-lg border border-red-200 bg-red-50 px-3 font-medium text-red-900 hover:bg-red-100 disabled:opacity-50"
            disabled={remove.isPending} onClick={() => remove.mutate()}>{remove.isPending ? t(Copy.Issues.Deleting) : t(Copy.Issues.ConfirmDeletion)}</button>
        </div>
      </div>}
    </article>
  )
}

function commentAuthor(comment: Comment, mode: 'mock' | 'api') {
  const { authorId } = comment
  if (authorId === null) return 'Anonymous'
  if (mode === 'mock' && authorId === mockAuthor) return 'You'
  if (mode === 'mock' && authorId === mockReviewer) return 'Anna Sokolova'
  return String(authorId)
}

function CommentDetails({ api, scope, mode, issueId, commentId }: {
  api: TaskSnipperApi
  scope: string
  mode: 'mock' | 'api'
  issueId: Issue['id']
  commentId: Comment['id']
}) {
  const query = useQuery({
    queryKey: [scope, 'comment', issueId, commentId],
    queryFn: () => api.getComment(issueId, commentId),
    refetchOnMount: 'always',
  })
  if (query.isPending) return <LoadingRows count={2} />
  if (query.isError) return <ErrorState error={query.error} retry={() => void query.refetch()} />
  const comment = query.data
  return (
    <div className="grid gap-3">
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <strong>{commentAuthor(comment, mode)}</strong><span className="text-xs text-muted">{t(Copy.Issues.Id) + " "}{comment.id}</span>
        <span className="text-xs text-muted"><DateText iso={comment.updatedAt} full /></span>
      </div>
      <p className="whitespace-pre-wrap wrap-anywhere">{comment.body}</p>
    </div>
  )
}
