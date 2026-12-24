#!/bin/sh
# sh tools/publish.sh : puts the site of Apex online, https://apex.danitrrga.com (Vercel project apex-docs).
# While the docs are offline (offlineTo in src/site.ts), every address gets a temporary redirect instead.
# sh tools/publish.sh --dry : does everything but that. Only the built pages go up, never the source.
# What goes live is what stands in master, so it stops anywhere else.
set -e
cd "$(dirname "$0")/.."
vercel="npx --yes vercel@69.5.1"

if [ "$1" != --dry ]; then
  git fetch -q origin master
  [ -z "$(git status --porcelain -- .)" ] || { echo "publish: there are changes that are not committed"; exit 1; }
  [ "$(git rev-parse HEAD)" = "$(git rev-parse origin/master)" ] || { echo "publish: this is not master of GitHub"; exit 1; }
fi

# stops at a page of the menu that is not written, and at a link that leads to none
export DOCS_COMPLETE=1
pnpm install --frozen-lockfile
pnpm build
pnpm docs-check

# what Vercel gets, in .vercel/output
out=.vercel/output
rm -rf "$out"
mkdir -p "$out/static"
away=$(node -e 'import("./src/site.ts").then(s => process.stdout.write(s.default.offlineTo ?? ""))')
if [ -n "$away" ]; then
  # nothing of the built site goes up, only the redirect
  printf '{ "version": 3, "routes": [{ "src": "/(.*)", "status": 307, "headers": { "Location": "%s" } }] }\n' "$away" > "$out/config.json"
  echo "publish: the docs of Apex are offline, its addresses lead to $away"
else
  cp -r dist/. "$out/static"
  # the files in _astro have a new name each time they change, so a browser may keep them; the logo is shown at once and looked up behind it.
  # The Markdown of a page is for agents: a search engine shows the page itself.
  cat > "$out/config.json" <<J
{ "version": 3, "routes": [
  { "src": "/_astro/(.*)", "headers": { "Cache-Control": "public, max-age=31536000, immutable" }, "continue": true },
  { "src": "/apex/logo-small.webp", "headers": { "Cache-Control": "public, max-age=3600, stale-while-revalidate=604800" }, "continue": true },
  { "src": "/docs/(.*)\\\\.md", "headers": { "Content-Type": "text/markdown; charset=utf-8", "X-Robots-Tag": "noindex" }, "continue": true },
  { "src": "/(.*)", "headers": { "X-Content-Type-Options": "nosniff", "Referrer-Policy": "strict-origin-when-cross-origin" }, "continue": true },
  { "handle": "filesystem" },
  { "handle": "error" },
  { "src": "/(.*)", "status": 404, "dest": "/404.html" }
] }
J
fi
node -e 'JSON.parse(require("fs").readFileSync(process.argv[1], "utf8"))' "$out/config.json"
[ "$1" = --dry ] && { echo "publish: the site is ready, nothing went online"; exit 0; }

$vercel deploy --prebuilt --prod --yes --project apex-docs --create-if-missing
if curl -sI https://apex.danitrrga.com/ | grep -qi 'DEPLOYMENT_NOT_FOUND'; then $vercel domains add apex.danitrrga.com apex-docs; fi
node tools/live-check.mjs
