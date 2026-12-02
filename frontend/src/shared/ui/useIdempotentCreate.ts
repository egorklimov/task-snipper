import { useMutation } from '@tanstack/react-query'
import { useRef } from 'react'

export function useIdempotentCreate<Body, Resource>(
  create: (body: Body, key?: string) => Promise<Resource>,
  onCreated: (resource: Resource) => void | Promise<void>,
) {
  const keys = useRef(new Map<string, string>())
  return useMutation({
    mutationFn: (body: Body) => {
      const payload = JSON.stringify(body)
      const key = keys.current.get(payload) ?? globalThis.crypto?.randomUUID?.()
      if (key) keys.current.set(payload, key)
      return create(body, key)
    },
    onSuccess: onCreated,
  })
}
