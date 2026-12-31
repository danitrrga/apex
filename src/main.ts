// The entry of the commands that are in TypeScript. src/door.mjs imports it with apex's own arguments; a command is found by the
// name lib/apex/routes.py gives it, and gets the words after that name.
type Command = (args: string[]) => number | Promise<number>;

// loaded when asked for: a command loads only its own module
const daemon = (verb: string): Command => async (args) => (await import('./commands/daemon.ts')).daemon([verb, ...args]);

const COMMANDS = new Map<string, Command>([
  ['daemon start', daemon('start')],
  ['daemon run', daemon('run')],
  ['daemon stop', daemon('stop')],
  ['daemon status', daemon('status')],
  ['factory build', async (args) => (await import('./commands/factory.ts')).factory(['build', ...args])],
]);

const argv = process.argv.slice(2);
const words = COMMANDS.has(argv.slice(0, 2).join(' ')) ? 2 : 1;
const command = COMMANDS.get(argv.slice(0, words).join(' '));
if (command) {
  // exitCode and not exit(): what the command wrote to a pipe is still on its way
  process.exitCode = await command(argv.slice(words));
} else {
  process.stderr.write(`apex: unknown command: ${argv[0]}\n`);
  process.exitCode = 2;
}
