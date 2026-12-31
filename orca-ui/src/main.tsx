import { createRoot } from 'react-dom/client'
import { orcaHost } from './host.ts'
import { Page } from './Page.tsx'
import './styles.css'

const host = orcaHost((globalThis as unknown as { orca: Parameters<typeof orcaHost>[0] }).orca)
createRoot(document.getElementById('root')!).render(<Page host={host} />)
