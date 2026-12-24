import { defineConfig } from 'astro/config';
import { docs } from 'plasma-webpage/src/docs/integration';
import apex from './src/site';

export default defineConfig({
  site: apex.url,
  integrations: [docs],
  markdown: { syntaxHighlight: false },
  devToolbar: { enabled: false },
});
