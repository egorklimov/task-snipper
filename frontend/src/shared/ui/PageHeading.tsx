import type { ReactNode, Ref } from 'react'

export function PageHeading({ id, title, description, actions, headingRef }: {
  id?: string
  title: string
  description?: string
  actions?: ReactNode
  headingRef?: Ref<HTMLHeadingElement>
}) {
  return (
    <header className="page-heading">
      <div className="min-w-0">
        <h1 id={id} ref={headingRef} tabIndex={headingRef ? -1 : undefined} className="wrap-anywhere">{title}</h1>
        {description && <p className="wrap-anywhere">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </header>
  )
}
