import { Copy, t } from '../../../i18n'
import { useId } from 'react'
import type { ComponentProps } from 'react'
import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'

function MarkdownLink({ href, children, ...props }: ComponentProps<'a'>) {
  if (!href) return <>{children}</>

  let url: URL
  try {
    url = new URL(href, window.location.href)
  } catch {
    return <>{children}</>
  }
  if (url.protocol !== 'http:' && url.protocol !== 'https:' && url.protocol !== 'mailto:') return <>{children}</>
  const external = url.protocol !== 'mailto:' && url.origin !== window.location.origin
  return <a {...props} href={href} target={external ? '_blank' : undefined} rel={external ? 'noopener noreferrer' : undefined}>
    {children}
  </a>
}

export function AssistantMarkdown({ reply }: { reply: string }) {
  const prefix = 'assistant-note-' + useId() + '-'

  return (
    <div className="assistant-markdown min-w-0 wrap-anywhere">
      <Markdown skipHtml remarkPlugins={[remarkGfm]} remarkRehypeOptions={{ clobberPrefix: prefix }}
        components={{
          a: ({ node: _node, href, ...props }) => (
            <MarkdownLink {...props} href={href}
              aria-describedby={props['aria-describedby'] === 'footnote-label' ? prefix + 'label' : props['aria-describedby']}
              onClick={(event) => {
                if (!href?.startsWith('#' + prefix)) return
                event.preventDefault()
                const note = document.getElementById(href.slice(1))
                if (!note) return
                note.tabIndex = -1
                note.focus()
                note.scrollIntoView({ block: 'nearest' })
              }} />
          ),
          h2: ({ node: _node, id, ...props }) => <h2 {...props} id={id === 'footnote-label' ? prefix + 'label' : id} />,
          img: ({ src, alt, title }) => <MarkdownLink href={src || undefined} title={title}>{alt || 'Image'}</MarkdownLink>,
          table: ({ children }) => (
            <div className="assistant-markdown-table" tabIndex={0} role="region" aria-label={t(Copy.Assistant.ScrollableTable)}>
              <table>{children}</table>
            </div>
          ),
        }}>{reply}</Markdown>
    </div>
  )
}
