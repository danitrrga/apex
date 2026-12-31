// Runs the *.test.ts files of the sidebar's two source folders whose name begins with one of the given names, or all of them, with
// Node's own runner. A run that looked at nothing is red: no file, or files without a test, exits 1.
import { existsSync, readdirSync } from 'node:fs'
import { join } from 'node:path'
import { run } from 'node:test'
import { spec } from 'node:test/reporters'

const names = process.argv.slice(2)
const files = [join(import.meta.dirname, '..', 'orca', 'src', 'reader'), join(import.meta.dirname, 'src')]
  .filter(existsSync)
  .flatMap((folder) => readdirSync(folder, { recursive: true })
    .filter((f) => f.endsWith('.test.ts'))
    .filter((f) => !names.length || names.some((n) => f.split(/[\\/]/).pop().startsWith(n)))
    .map((f) => join(folder, f)))

let tests = 0
if (files.length) {
  const stream = run({ files })
  const count = (event) => {
    // A file with no test in it reports itself as one, named by its path.
    if (event.details.type !== 'suite' && event.skip === undefined && !files.includes(event.name)) tests++
  }
  stream.on('test:pass', count)
  stream.on('test:fail', (event) => {
    process.exitCode = 1
    count(event)
  })
  stream.compose(spec).pipe(process.stdout)
  await new Promise((done) => stream.on('end', done))
}
console.log(`${files.length} test file(s), ${tests} test(s) ran`)
if (!tests) process.exitCode = 1
