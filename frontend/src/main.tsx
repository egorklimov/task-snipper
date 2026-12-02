import '@fontsource-variable/source-sans-3'
import '@fontsource-variable/source-serif-4'
import './styles.css'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { App } from './app/App'
import { initializeBrowserTracing } from './observability/actions'

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: false, staleTime: 15_000 } },
})

function render() {
  createRoot(document.getElementById('root')!).render(
    <StrictMode>
      <QueryClientProvider client={queryClient}>
        <App />
      </QueryClientProvider>
    </StrictMode>,
  )
}

void initializeBrowserTracing()
  .catch(() => { console.warn('Browser tracing could not be initialized.') })
  .then(render)
