// The door from bin/apex to the commands in TypeScript. Plain JavaScript, so that a Node too old for the .ts files can still read
// it and say what is needed.
import { readFileSync } from 'node:fs';

const floor = JSON.parse(readFileSync(new URL('./package.json', import.meta.url), 'utf8')).engines.node.replace('>=', '');
const [major, minor] = process.versions.node.split('.').map(Number);
const [wantMajor, wantMinor] = floor.split('.').map(Number);

if (major < wantMajor || (major === wantMajor && minor < wantMinor)) {
  process.stderr.write(`apex: this command needs Node ${floor} or newer, this one is ${process.versions.node}: https://nodejs.org/\n`);
  process.exitCode = 1;
} else {
  await import('./main.ts');
}
