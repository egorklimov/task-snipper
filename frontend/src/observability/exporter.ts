import { trace } from '@opentelemetry/api'
import { OTLPTraceExporter } from '@opentelemetry/exporter-trace-otlp-http'
import { resourceFromAttributes } from '@opentelemetry/resources'
import { BatchSpanProcessor, TracerProvider } from '@opentelemetry/sdk-trace'

export function registerBrowserExporter() {
  const url = new URL('/_telemetry/v1/traces', window.location.origin).href
  const provider = new TracerProvider({
    resource: resourceFromAttributes({ 'service.name': 'tasksnipper-ui' }),
    spanProcessors: [
      new BatchSpanProcessor({ exporter: new OTLPTraceExporter({ url }) }),
    ],
  })
  trace.setGlobalTracerProvider(provider)
}
