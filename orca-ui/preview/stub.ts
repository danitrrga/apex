// The preview's stand-in for Orca's frame API: `sidebar.get` answers with the sample View, the actions answer as the worker would. It runs
// before the app's modules, which read `globalThis.orca` once when they load. It also lays Orca's theme variables on the page, light or
// dark as `?theme=` says, with values close to Orca's own default themes.
import { sampleView } from './sample'

const params = new URLSearchParams(location.search)
const theme = params.get('theme') === 'light' ? 'light' : 'dark'
const vars: Record<string, Record<string, string>> = {
  dark: {
    background: '#0f0f11', foreground: '#e7e7ea', card: '#151518', muted: '#1d1d21', 'muted-foreground': '#8b8b94', border: '#27272c',
    primary: '#3d7bff', 'primary-foreground': '#ffffff', ring: '#3d7bff', radius: '0.5rem'
  },
  light: {
    background: '#ffffff', foreground: '#18181b', card: '#fafafa', muted: '#f2f2f4', 'muted-foreground': '#6f6f78', border: '#e4e4e8',
    primary: '#0057ff', 'primary-foreground': '#ffffff', ring: '#0057ff', radius: '0.5rem'
  }
}
document.documentElement.className = theme
for (const [k, v] of Object.entries(vars[theme])) document.documentElement.style.setProperty(`--orca-${k}`, v)
if (params.get('width')) document.body.style.width = `${params.get('width')}px`

const reply = (message: string) => Promise.resolve({ ok: true, message })
;(globalThis as unknown as { orca: unknown }).orca = {
  plugin: {
    request(name: string, input?: { kind?: string; pr?: number }) {
      if (name === 'sidebar.get' || name === 'sidebar.refresh') return Promise.resolve({ view: sampleView(Date.now()) })
      if (name === 'sidebar.action') return reply(input?.kind === 'arm' ? `#${input.pr} armed` : `#${input?.pr} ${input?.kind}: done (preview)`)
      return reply('')
    },
    on() {
      return { dispose() {} }
    }
  },
  shell: { openExternal: () => Promise.resolve({ opened: true }) }
}
