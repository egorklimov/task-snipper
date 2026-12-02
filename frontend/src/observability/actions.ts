import { ROOT_CONTEXT, SpanStatusCode, trace } from '@opentelemetry/api'
import { W3CTraceContextPropagator } from '@opentelemetry/core'

const enabled = import.meta.env.VITE_TASKSNIPPER_OTEL_ENABLED === 'true'
const tracer = trace.getTracer('tasksnipper-ui')
const propagator = new W3CTraceContextPropagator()

export async function initializeBrowserTracing() {
  if (enabled) {
    const { registerBrowserExporter } = await import('./exporter')
    registerBrowserExporter()
  }
}

export async function traceAction<T>(
  baseUrl: string,
  action: string,
  request: (headers: Record<string, string>) => Promise<T>,
): Promise<T> {
  if (!enabled || new URL(baseUrl, window.location.href).origin !== window.location.origin) {
    return request({})
  }
  const span = tracer.startSpan(action, {}, ROOT_CONTEXT)
  const headers: Record<string, string> = {}
  propagator.inject(trace.setSpan(ROOT_CONTEXT, span), headers, {
    set: (carrier, name, value) => { carrier[name] = value },
  })
  try {
    return await request(headers)
  } catch (error) {
    span.setStatus({ code: SpanStatusCode.ERROR })
    throw error
  } finally {
    span.end()
  }
}
