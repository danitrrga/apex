// A still of every drawing, made when the site is built: Chrome draws each formula once at the second where the living drawing starts, and the page
// shows that until the living one is there, or for good where there is no WebGL 2. Nothing is committed, and a new drawing on the landing page needs nothing.
// A still is measured in the units of its formula (Drawing.astro), so it stands on the same place at every size of the screen.
import { createHash } from 'node:crypto';
import { readFileSync, writeFileSync } from 'node:fs';
import { extname } from 'node:path';
import type { AstroIntegration } from 'astro';
import service from 'astro/assets/services/sharp';
import { chromium, type Page } from 'playwright-core';

// The first screen of each list is where the still is drawn, at two pixels for each point; it is as wide and high as any of the list needs. 759: the phone of the stylesheets.
const screens = {
  phone: [[393, 852], [360, 780], [430, 932], [320, 568], [759, 400]],
  wide: [[1440, 900], [760, 1024], [1024, 768], [1074, 1200], [1280, 720], [1920, 1080], [2560, 1440]],
} as const;
// AVIF, and WebP for a browser that does not know it (Safari before 16)
const QUALITY = { phone: { avif: 40, webp: 30 }, wide: { avif: 20, webp: 12 } };
const settings = { service: { config: {} } } as Parameters<typeof service.transform>[2];
const types: Record<string, string> = { '.html': 'text/html', '.css': 'text/css', '.js': 'text/javascript', '.svg': 'image/svg+xml', '.webp': 'image/webp', '.png': 'image/png', '.woff2': 'font/woff2' };

/** For each drawing its box and its unit, in pixels. */
const measure = (page: Page) => page.evaluate(() => [...document.querySelectorAll<HTMLElement>('.art')].map((art) => {
  const unit = art.appendChild(Object.assign(document.createElement('i'), { className: 'unit' }));
  const sizes = { w: art.clientWidth, h: art.clientHeight, x: unit.getBoundingClientRect().width, y: unit.getBoundingClientRect().height };
  unit.remove();
  return sizes;
}));

async function stills(page: Page, list: (typeof screens)[keyof typeof screens]) {
  const seen = [];
  for (const [width, height] of list) {
    await page.setViewportSize({ width, height });
    seen.push(await measure(page));
  }
  await page.setViewportSize({ width: list[0][0], height: list[0][1] });
  await page.evaluate(() => { (window as any).arts = [...document.querySelectorAll('.art')]; });
  const made = [];
  for (const [n, first] of (seen[0] ?? []).entries()) {
    // whole pairs of characters more than on the first screen, so that on a screen as wide as that one the same character stands on the same place
    const width = first.w + 8 * Math.ceil((Math.max(...seen.map((at) => at[n]!.w / at[n]!.x)) * first.x - first.w) / 8);
    const height = first.h + 16 * Math.ceil((Math.max(...seen.map((at) => at[n]!.h / at[n]!.y)) * first.y - first.h) / 16);
    const w = width / first.x;
    const h = height / first.y;
    const png = await page.evaluate(async ([n, width, height, unit, span]) => {
      const art: HTMLElement = (window as any).arts[n];
      const canvas = art.querySelector('canvas')!;
      Object.assign(canvas.dataset, { unit, span });
      art.style.cssText = `position:fixed;inset:0 auto auto 0;width:${width}px;height:${height}px;mask:none`;
      document.body.append(art); // out of every box that could cut it
      const end = Date.now() + 60000;
      while (!('ready' in canvas.dataset) || canvas.width !== width * devicePixelRatio || canvas.height !== height * devicePixelRatio) {
        if (Date.now() > end) throw new Error(`stills: ${canvas.dataset['art']} was not drawn. Has this Chrome WebGL 2?`);
        await new Promise((go) => setTimeout(go, 50));
      }
      return canvas.toDataURL('image/png');
    }, [n, width, height, first.y, w] as const);
    made.push({ w, h, png: Buffer.from(png.slice(png.indexOf(',') + 1), 'base64') });
  }
  return made;
}

export const drawnAtBuild: AstroIntegration = {
  name: 'stills',
  hooks: {
    'astro:build:done': async ({ dir, logger }) => {
      const file = new URL('index.html', dir);
      const html = readFileSync(file, 'utf8');
      const browser = await chromium.launch({ channel: 'chrome', args: ['--enable-unsafe-swiftshader'] }); // a machine without a graphics card draws too, only slower
      const from = 'http://stills.localhost';
      const made = await Promise.all((['phone', 'wide'] as const).map(async (screen) => {
        const page = await browser.newPage({ deviceScaleFactor: 2 });
        await page.route('**/*', (route) => {
          const path = new URL(route.request().url()).pathname;
          return route.fulfill({ contentType: types[extname(path)] ?? 'text/html', body: readFileSync(new URL(`.${path === '/' ? '/index.html' : path}`, dir)) });
        });
        await page.goto(`${from}/?still`);
        return Promise.all((await stills(page, screens[screen])).map(async ({ w, h, png }) => {
          const file = async (format: 'avif' | 'webp') => {
            const { data } = await service.transform(png, { src: '', format, quality: QUALITY[screen][format] }, settings, logger);
            const name = `_astro/still-${screen}.${createHash('sha256').update(data).digest('hex').slice(0, 8)}.${format}`;
            writeFileSync(new URL(name, dir), data);
            return { name, size: `${(data.length / 1024).toFixed(0)} KB` };
          };
          const [avif, webp] = await Promise.all([file('avif'), file('webp')]);
          const { data: blur } = await service.transform(png, { src: '', format: 'webp', quality: 70, width: 72 }, settings, logger);
          return { screen, avif, webp, blur: `data:image/webp;base64,${Buffer.from(blur).toString('base64')}`, style: `--${screen}-w:${w.toFixed(4)};--${screen}-h:${h.toFixed(4)}` };
        }));
      }));
      await browser.close();
      const [phone = [], wide = []] = made;
      let n = 0;
      writeFileSync(file, html.replace(/<div class="art" style="([^"]*)"([^>]*)>/g, (_, style, rest) => {
        const small = phone[n]!;
        const large = wide[n]!;
        n++; // lazy: the first one starts when the page is laid out, after the files the words need, and the others when the first is here (ascii.ts)
        return `<div class="art" style="${style};${small.style};${large.style}"${rest}><picture class="unit"><source media="(max-width:759px)" srcset="${small.blur}"><img src="${large.blur}" alt="" decoding="sync"></picture><picture class="unit still"><source media="(max-width:759px)" type="image/avif" srcset="/${small.avif.name}"><source media="(max-width:759px)" srcset="/${small.webp.name}"><source type="image/avif" srcset="/${large.avif.name}"><img src="/${large.webp.name}" alt="" decoding="sync" loading="lazy"></picture>`;
      }));
      if (!n || n !== phone.length || n !== wide.length) throw new Error(`stills: ${n} drawings in the page, ${phone.length} and ${wide.length} stills`);
      for (const list of made) logger.info(`${list[0]!.screen}: ${list.map(({ avif, webp }) => `${avif.size} (${webp.size})`).join(', ')}`);
    },
  },
};
