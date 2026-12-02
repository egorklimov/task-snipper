import { useEffect, useRef } from 'react'
import type { ReactNode, RefObject } from 'react'

export function TaskDropdown({ label, summary, summaryClassName, children, onOpen, align = 'right', triggerRef }: {
  label: string
  summary: ReactNode
  summaryClassName: string
  children: (close: () => void) => ReactNode
  onOpen?: () => void
  align?: 'left' | 'right'
  triggerRef?: RefObject<HTMLElement | null>
}) {
  const menu = useRef<HTMLDetailsElement>(null)
  const localTrigger = useRef<HTMLElement>(null)
  const trigger = triggerRef ?? localTrigger

  useEffect(() => {
    function closeOutside(event: PointerEvent) {
      const current = menu.current
      if (current?.open && event.target instanceof Node && !current.contains(event.target)) current.open = false
    }
    document.addEventListener('pointerdown', closeOutside)
    return () => document.removeEventListener('pointerdown', closeOutside)
  }, [])

  function close() {
    if (menu.current) menu.current.open = false
    trigger.current?.focus({ preventScroll: true })
  }

  return (
    <details ref={menu} className="group relative min-w-0"
      onToggle={(event) => { if (event.currentTarget.open) onOpen?.() }}
      onKeyDown={(event) => {
        if (event.key === 'Escape' && menu.current?.open) {
          event.preventDefault()
          event.stopPropagation()
          close()
        }
      }}>
      <summary ref={trigger} aria-label={label} title={label}
        className={summaryClassName + ' cursor-pointer list-none group-open:bg-selected [&::-webkit-details-marker]:hidden'}>
        {summary}
      </summary>
      <div className={'absolute top-full z-10 mt-1 grid max-h-60 min-w-36 max-w-[min(16rem,65vw)] overflow-auto rounded-lg border border-line bg-surface p-1 ' + (align === 'right' ? 'right-0' : 'left-0')}>
        {children(close)}
      </div>
    </details>
  )
}
