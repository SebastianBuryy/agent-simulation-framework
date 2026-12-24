import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { RouterProvider } from '@tanstack/react-router'
import { MotionConfig } from 'motion/react'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { makeRouter } from './router'
import './styles.css'

// The app runs on this computer, so it can be reached when the browser says it is offline.
const networkMode = 'always'
const client = new QueryClient({
  defaultOptions: { queries: { retry: 1, networkMode }, mutations: { networkMode } },
})
const router = makeRouter(client)
const container = document.getElementById('root')
if (!container) throw new Error('index.html has no #root element')

createRoot(container).render(
  <StrictMode>
    <QueryClientProvider client={client}>
      <MotionConfig reducedMotion="user">
        <RouterProvider router={router} />
      </MotionConfig>
    </QueryClientProvider>
  </StrictMode>,
)
