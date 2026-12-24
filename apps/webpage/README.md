# The website of Apex

The site of https://apex.danitrrga.com. It needs Node 22.18 or later, pnpm and, for the checks, an installed Chrome; nothing of it is part of the plugin, and no test of apex needs it. Run the commands in this folder.

```sh
pnpm install
pnpm dev          # http://localhost:4321, reloads when a file is saved
pnpm build        # checks the types, then writes dist/
pnpm docs-check   # tries the built docs in Chrome
sh tools/publish.sh   # builds, checks and puts the site online (Vercel, project apex-docs); only from master; --dry stops before that
```

The docs are offline while the landing page is made: `offlineTo` in `src/site.ts` is set, so publishing puts up a redirect to that address and nothing else. Delete the line and publish to bring them back.

## What is here, and what comes from Plasma

The design and the code of the docs are those of the website of Plasma, `apps/webpage` in [danitrrga/plasma](https://github.com/danitrrga/plasma). `package.json` takes that folder at one commit, as the package `plasma-webpage`. To take a newer one, change the commit there and run `pnpm install`.

Here is only what is Apex's own:

- `src/site.ts`: the name, the addresses, the menu.
- `src/content/docs/apex/`: the text of the docs.
- `src/pictures.ts` and `src/way.ts`: the picture of the whole of Apex.
- `public/apex/`: the logo and the icons.
- `src/pages/index.astro`: the start of the site. It only leads to `/docs/`; the landing page goes here, with a look of its own.

The landing page takes nothing from Plasma unless it imports it: a component as `plasma-webpage/src/components/NAME.astro`, the values and the look of the shared parts as `plasma-webpage/src/design-system/system.css`.
