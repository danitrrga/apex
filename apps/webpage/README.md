# The website of Apex

The site of https://apex.danitrrga.com. It needs Node 22.18 or later, pnpm and an installed Chrome, for the build and the checks; nothing of it is part of the plugin, and no test of apex needs it. Run the commands in this folder.

```sh
pnpm install
pnpm dev          # http://localhost:4321, reloads when a file is saved
pnpm build        # checks the types, then writes dist/
pnpm docs-check   # tries the built docs in Chrome, and looks whether the README of the repository still shows their picture
pnpm readme-tree  # draws that picture again for the README, in docs/tree-*.svg, with its list; run it after a change of src/way.ts or of the list in what-apex-is.md
sh tools/publish.sh   # builds, checks and puts the site online (Vercel, project apex-docs); only from master; --dry stops before that
```

To take the site offline, set `offlineTo` in `src/site.ts` to an address and publish: every page then leads there.

## What is here, and what comes from Plasma

The design and the code of the docs are those of the website of Plasma, `apps/webpage` in [danitrrga/plasma](https://github.com/danitrrga/plasma). `package.json` takes that folder at one commit, as the package `plasma-webpage`. To take a newer one, change the commit there and run `pnpm install`.

Here is only what is Apex's own:

- `src/site.ts`: the name, the addresses, the menu.
- `src/content/docs/apex/`: the text of the docs.
- `src/pictures.ts` and `src/way.ts`: the picture of the whole of Apex.
- `public/apex/`: the logo and the icons.
- `src/pages/index.astro`: the landing page, one line for each section.

## The landing page

It has a look of its own. What it shares with Plasma it imports: a component as `plasma-webpage/src/components/NAME.astro`, the values and the look of the shared parts as `plasma-webpage/src/design-system/system.css`. The page is plain HTML when it arrives; its only scripts are the drawings, the copy buttons and closing the small-screen menu.

- `src/components/` are the parts. `Drawing.astro` is the canvas of every drawing.
- `src/scripts/drawings.ts` has the formula of each drawing (`vessel` is the first screen, `waves` the lanes, `fan` the readers' opening, `folds` the quiet end), `ascii.ts` turns its light into characters.
- `src/plates.ts` has the geometry of the six plates of the platform, `Plate.astro` draws one of them, with small copies of the cards on it. They are lines in the page, not a drawing in characters.
- In `src/styles/`: `apex.css` has the palette and `.art`, `cards.css` the grid, shared panel surface and small cards, `window.css` the window of the first screen, `why.css` the platform and the comparison, `stream.css` the workflow as one picture, `proof.css` the readers, the gate and the statement, `page.css` the layout.
- Small screens: each file ends with its own rules, mainly for up to 1073 pixels (a tablet) and up to 759 (a phone); a file may have a few more.
- `src/stills.ts` makes a still of each drawing at the end of every build, with the installed Chrome. The page shows it until the living drawing is ready, and keeps it where there is no WebGL 2. A new drawing gets one by itself; `pnpm dev` shows none.
- Add `?still` to the address to see the drawings stand still (`?still=35` shows second 35).
