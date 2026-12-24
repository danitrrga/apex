// node tools/live-check.mjs : asks the live site for what matters, for up to two minutes, because a new domain needs a moment.
import site from '../src/site.ts'
const away = site.offlineTo
const get = url => fetch(url, {redirect: 'manual', signal: AbortSignal.timeout(10000)})
const wrong = async () => {
  const faults = [], check = (ok, what) => ok || faults.push(what)
  try {
    // while the docs are offline, every address leads away for now
    if (away) for (const path of ['/', '/docs/', '/docs/install/', '/docs/install.md', '/sitemap.xml', '/docs/search.json']) {
      const answer = await get(site.url + path); check(answer.status === 307 && answer.headers.get('location') === away, `${path} does not lead to ${away} (${answer.status})`)
    } else {
      const [own, first, map, lost, md, root] = await Promise.all(['/docs/install/', '/docs/', '/sitemap.xml', '/docs/no-such-page/', '/docs/install.md', '/'].map(x => get(site.url + x)))
      check(own.status === 200 && (await own.text()).includes(`rel="canonical" href="${site.url}/docs/install/"`), `/docs/install/ does not show its page (${own.status})`)
      check(first.status === 200, `/docs/ answers ${first.status}`); check(lost.status === 404 && (await lost.text()).includes('No page here'), `a wrong address does not show the page for it (${lost.status})`)
      check(md.status === 200 && /markdown/.test(md.headers.get('content-type')), 'the Markdown of a page is not served as Markdown')
      const listed = [...(await map.text()).matchAll(/<loc>([^<]*)</g)].map(m => m[1]); check(listed.length > 10, 'the sitemap is missing')
      for (const [url, status] of await Promise.all(listed.map(async x => [x, (await get(x)).status]))) check(status === 200, `${url} answers ${status}`)
      const front = await root.text(); check(root.status === 200 && front.includes(`rel="canonical" href="${site.url}/"`) && front.includes('href="/docs/"'), `the landing page is not at the bare address (${root.status})`)
    }
  } catch (e) { faults.push(`${site.url}: ${e.cause?.code ?? e.message}`) }
  return faults
}
let faults = await wrong()
for (const end = Date.now() + 120000; faults.length && Date.now() < end; faults = await wrong()) await new Promise(go => setTimeout(go, 5000))
for (const fault of faults) console.log('WRONG', fault)
console.log(faults.length ? `${faults.length} faults on the live site` : away ? 'the docs of Apex lead away, as they should' : 'the site is online and answers as it should')
process.exit(faults.length ? 1 : 0)
