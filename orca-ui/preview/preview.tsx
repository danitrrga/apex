// The sidebar outside Orca, on sample data: `npm run preview` builds it into dist/, and dist/preview.html?tab=wave|plan|prs|activity&theme=
// dark|light&width=380 shows one view. For working on the look; nothing of it ships in the plugin.
import './stub'
import { createRoot } from 'react-dom/client'
import { App, type Tab } from '../src/App'
import '../src/styles.css'

const tab = (new URLSearchParams(location.search).get('tab') ?? 'wave') as Tab
createRoot(document.getElementById('root')!).render(<App initialTab={tab} />)
