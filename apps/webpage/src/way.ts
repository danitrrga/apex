// The picture of the whole of Apex: a tree that grows down out of the logo. The solid line is the work, quiet so that the cards lead; every step on it is a card with its sign,
// its name and who does it, and the cards of the person have a bright edge. The line splits where agents work side by side and joins again; a dashed line
// is a way that is taken only sometimes. SVG with real text, once for a wide page and once for a narrow one. The page's Markdown holds the same
// steps as a list, between `<!-- picture: way -->` and `<!-- /picture -->`: it stays on the page for a screen reader, and the search reads it.
import { icons } from 'plasma-webpage/src/icons';

const signs = {
  ...icons,
  say: 'M2.5 3.500h11v7.500h-6l-3 2.500v-2.500h-2z',
  eye: 'M1.500 8c3-5.500 10-5.500 13 0-3 5.500-10 5.500-13 0zM8 10a2 2 0 100-4 2 2 0 000 4z',
  aim: 'M8 12.500a4.500 4.500 0 100-9 4.500 4.500 0 000 9zM8 1.500v4M8 10.500v4M1.500 8h4M10.500 8h4',
  code: 'M5.500 4.500L2 8l3.500 3.500M10.500 4.500L14 8l-3.500 3.500',
  tool: 'M13.300 4.700l-2.300 2.300-2-2 2.300-2.300a3.700 3.700 0 00-4.800 4.800L2.700 11.300a1.400 1.400 0 002 2l3.800-3.800a3.700 3.700 0 004.800-4.800z',
  point: 'M4 2.500l9 5-4 1.200-1.700 4z',
  pull: 'M4.500 5.500v5M4.500 5.500a1.500 1.500 0 100-3 1.500 1.500 0 000 3zM4.500 13.500a1.500 1.500 0 100-3 1.500 1.500 0 000 3zM11.500 13.500a1.500 1.500 0 100-3 1.500 1.500 0 000 3zM11.500 10.500v-4c0-1.500-.5-2.500-2-2.500h-1.500M9.500 2.500L8 4l1.500 1.500',
  merge: 'M4.500 5.500v5M4.500 5.500a1.500 1.500 0 100-3 1.500 1.500 0 000 3zM4.500 13.500a1.500 1.500 0 100-3 1.500 1.500 0 000 3zM11.500 9.500a1.500 1.500 0 100-3 1.500 1.500 0 000 3zM4.500 5.500c0 2 2.500 2.500 5.500 2.500',
  clock: 'M8 13.500a5.500 5.500 0 100-11 5.500 5.500 0 000 11zM8 5v3.200l2.200 1.300',
  compass: 'M8 13.500a5.500 5.500 0 100-11 5.500 5.500 0 000 11zM10.300 5.700L9 9l-3.300 1.300L7 7z',
  tag: 'M2.500 2.500h5.500l5.500 5.500-5.500 5.500-5.500-5.500zM5.400 5.300v.2',
};

type Who = 'you' | 'agent' | 'program';
type Sign = keyof typeof signs;

interface Step { who: Who; sign: Sign; text: string; more?: string }
type Part =
  /** `line`: a line comes in from the right, or leaves to the right. */
  | { is: 'one'; line?: 'risk out' | 'risk in' } & Step
  /** Several agents at once. */
  | { is: 'fan'; each: [Sign, string][]; then?: string }
  /** Only sometimes: a line that leaves the trunk and, unless it `ends` there, comes back. On a wide page it can stand `right`, and what comes next can stand `beside` it. */
  | { is: 'side'; when: string; steps: Step[]; ends?: boolean; right?: boolean; beside?: boolean }
  /** Agents leave the trunk, work, and come back one after the other. */
  | { is: 'wave'; name: string; says: string; then?: string; tasks: string[] }
  | { is: 'scopes' } | { is: 'risks' };

/** The other ways into a session, two on each side of the talk. */
const doors: { typed: string; does: string; sign: Sign }[] = [
  { typed: 'catch-up', does: 'Is old work still needed?', sign: 'clock' },
  { typed: 'recap', does: 'See where you left off', sign: 'find' },
  { typed: 'wayfinder', does: 'Find out how big it is', sign: 'compass' },
  { typed: 'heal', does: 'Fix a bug in the chat', sign: 'tool' },
];
const talk = { typed: '/apex:discuss', does: 'Build something new' };
/** How big a piece of work can be. The first two leave the tree, the middle one is the trunk. */
const scopes = ['tiny: just do it', 'a fix: heal', 'one phase', 'several phases', 'a milestone'];
/** What the risk of a change decides: who reviews it, and who merges it. */
const risks: { risk: string; seats: Sign[]; review: [string, string] }[] = [
  { risk: 'low', seats: [], review: ['No', 'review'] },
  { risk: 'medium', seats: ['eye'], review: ['One', 'reviewer'] },
  { risk: 'high', seats: ['eye', 'eye'], review: ['Two', 'models'] },
  { risk: 'critical', seats: ['eye', 'eye', 'shield'], review: ['Two, and', 'security'] },
];
const repair = 'Findings are checked, repaired, and reviewed again';
const github: Step = { who: 'program', sign: 'merge', text: 'GitHub merges', more: 'Needs the review gate. Or you merge' };

const stages: { name: string; typed: string; parts: Part[] }[] = [
  { name: 'Talk', typed: '/apex:discuss', parts: [
    { is: 'fan', each: [['folder', 'Read the project'], ['code', 'Read the code'], ['file', 'Read old decisions'], ['clock', 'Read the history']] },
    { is: 'one', who: 'agent', sign: 'compass', text: 'Wayfinder suggests how big' },
    { is: 'one', who: 'you', sign: 'ok', text: 'Pick how big to go', more: 'A phase: one piece of work, or a few parts' },
    { is: 'scopes' },
    { is: 'side', beside: true, when: 'a new screen', steps: [{ who: 'agent', sign: 'edit', text: 'Draw some versions' }, { who: 'you', sign: 'ok', text: 'Settle on one' }] },
    { is: 'one', who: 'you', sign: 'say', text: 'Answer what is still open', more: 'Saved in .apex/, in your words' },
  ] },
  { name: 'Check and plan', typed: '/apex:premortem', parts: [
    { is: 'fan', each: [['warn', 'Why would it fail?'], ['find', 'Is it all true?']], then: 'tag the effort: small, normal, big' },
    { is: 'side', when: 'it would fail', steps: [{ who: 'you', sign: 'say', text: 'Talk again' }], ends: true },
    { is: 'one', line: 'risk out', who: 'agent', sign: 'file', text: 'Write the plan', more: 'And tag its hidden risks' },
    { is: 'one', who: 'agent', sign: 'aim', text: 'Try to break the plan', more: 'Skipped when the effort is small' },
    { is: 'one', who: 'you', sign: 'ok', text: 'Say yes, or send it back', more: 'No code is written before this' },
  ] },
  { name: 'Build', typed: '/apex:execute', parts: [
    { is: 'one', who: 'program', sign: 'term', text: 'Run your tests', more: 'If they fail now, nothing starts' },
    { is: 'wave', name: 'Wave 1', says: 'Each agent takes one task, in its own copy, and brings back finished code', then: 'Then your quick tests run, if you set any', tasks: ['Task 3', 'Task 2', 'Task 1'] },
    { is: 'wave', name: 'Wave 2', says: 'Starts from what wave 1 brought back, and so on, until the plan is done', tasks: ['Task 5', 'Task 4'] },
    { is: 'one', who: 'program', sign: 'term', text: 'Run every test' },
    { is: 'side', when: 'they fail', steps: [{ who: 'agent', sign: 'tool', text: 'Repair it', more: 'After two tries, it asks you' }] },
    { is: 'side', right: true, when: 'a screen changed', steps: [{ who: 'agent', sign: 'point', text: 'Use it like a person', more: 'Repair what is broken' }] },
    { is: 'one', who: 'you', sign: 'eye', text: 'Look at the result', more: 'For a screen, or if you ask. Then the next part' },
  ] },
  { name: 'Review and merge', typed: 'By itself, after the build', parts: [
    { is: 'one', who: 'agent', sign: 'pull', text: 'Open the pull request' },
    { is: 'one', line: 'risk in', who: 'program', sign: 'tag', text: 'Set the risk', more: 'From the files it touches, and the tags' },
    { is: 'risks' },
  ] },
];

type Point = [number, number];

/** A line along `points`, its corners as round as `most` and the room allow. */
function line(points: Point[], look = 'some', most = 18) {
  const [first, ...rest] = points as [Point, ...Point[]];
  let d = `M${first[0]} ${first[1]}`;
  rest.forEach(([x, y], k) => {
    const after = rest[k + 1];
    const [fromX, fromY] = points[k] as Point;
    if (!after) { d += `L${x} ${y}`; return; }
    // The first and the last piece may be all corner; one in the middle shares its length between its two.
    const [before, next] = [Math.hypot(x - fromX, y - fromY), Math.hypot(after[0] - x, after[1] - y)];
    const r = Math.min(most, k ? before / 2 : before, rest[k + 2] ? next / 2 : next);
    const near = ([a, b]: Point) => { const far = Math.hypot(a - x, b - y) || 1; return [x + (a - x) / far * r, y + (b - y) / far * r] as Point; };
    const [[inX, inY], [outX, outY]] = [near([fromX, fromY]), near(after)];
    const turn = (inX - x) * (outY - y) - (inY - y) * (outX - x) > 0 ? 0 : 1;
    d += r ? `L${inX} ${inY}A${r} ${r} 0 0 ${turn} ${outX} ${outY}` : `L${x} ${y}`;
  });
  return `<path class="l ${look}" d="${d}"/>`;
}

const text = (words: string, x: number, y: number, look = '', anchor = 'start') => `<text class="${look}" x="${x}" y="${y}" text-anchor="${anchor}">${words}</text>`;
const icon = (sign: Sign, x: number, y: number, look = '', k = 1) => `<path class="sign ${look}" transform="translate(${x - 8 * k} ${y - 8 * k}) scale(${k})" d="${signs[sign]}"/>`;
const dot = (x: number, y: number, look = '') => `<circle class="home ${look}" cx="${x}" cy="${y}" r="${look ? 3 : 4}"/>`;

/** Which way a long line goes. */
const point = (x: number, y: number, to: 'down' | 'left') => `<path class="point" d="${to === 'down' ? `M${x - 4} ${y - 3}h8l-4 7z` : `M${x + 3} ${y - 4}v8l-7-4z`}"/>`;

/** A step: its sign, its name, and who does it. */
function card({ who, sign, text: words, more }: Step, x: number, y: number, w: number, h = 42, tag = true) {
  const from = x - w / 2;
  const at = from + h / 2;
  const box = h - 14;
  return `<rect class="card ${who}" x="${from}" y="${y - h / 2}" width="${w}" height="${h}"/>`
    + (who === 'program' ? `<circle class="in ${who}" cx="${at}" cy="${y}" r="${box / 2}"/>` : `<rect class="in ${who}" x="${at - box / 2}" y="${y - box / 2}" width="${box}" height="${box}"/>`)
    + icon(sign, at, y, who)
    + text(words, from + h + 2, more ? y - 2.5 : y + 5, `name ${who}`) + (more ? text(more, from + h + 2, y + 13, `s ${who}`) : '')
    + (tag ? text(who, from + w - 14, more ? y - 3 : y + 4, `who ${who}`, 'end') : '');
}
/** One of several agents at once: only its sign and its name. */
const small = (sign: Sign, words: string, x: number, y: number, w: number) =>
  `<rect class="card agent" x="${x - w / 2}" y="${y - 16}" width="${w}" height="32"/>${icon(sign, x - w / 2 + 20, y, 'agent')}${text(words, x - w / 2 + 37, y + 4.5, 'name task')}`;
const seat = (sign: Sign, x: number, y: number, size: number) => `<rect class="card agent" x="${x - size / 2}" y="${y - size / 2}" width="${size}" height="${size}"/>${icon(sign, x, y, 'agent', size / 34)}`;

const wide_ = (words: string) => words.length * 6.1 + 18;
/** The name of a line, on the line. */
const chip = (words: string, x: number, y: number, look = '', w = wide_(words)) =>
  `<rect class="chip ${look}" x="${x - w / 2}" y="${y - 11}" width="${w}" height="22"/>${text(words, x, y + 4, look ? 's ink' : 's', 'middle')}`;

/** `words` in lines of at most `most` letters. */
function wrap(words: string, most: number) {
  const out = [''];
  for (const word of words.split(' ')) {
    const now = out[out.length - 1] as string;
    if (now && now.length + word.length >= most) out.push(word); else out[out.length - 1] = now ? `${now} ${word}` : word;
  }
  return out;
}

const svg = (name: string, width: number, height: number, inside: string) =>
  `<svg class="${name}" viewBox="0 0 ${width} ${height}" width="${width}" height="${height}" aria-hidden="true"><defs><pattern id="dots-${name}" width="20" height="20" patternUnits="userSpaceOnUse"><path class="dot" d="M10 8.800l1.200 1.200-1.200 1.200-1.200-1.200z"/></pattern></defs><rect width="${width}" height="${height}" fill="url(#dots-${name})"/>${inside}</svg>`;

const logo = (x: number, y: number, size: number) => `<rect class="card logo" x="${x - size / 2}" y="${y}" width="${size}" height="${size}"/><image href="/apex/logo-small.webp" x="${x - size * .33}" y="${y + size * .207}" width="${size * .66}" height="${size * .587}"/>`;

function wide() {
  const [W, x, w, sx, right, rx] = [950, 475.5, 330, 164.5, 762.5, 902.5];
  const columns = [94.5, 281.5, x, 669.5, 856.5];
  const at = (k: number) => columns[k] as number;
  const back: string[] = [], lines: string[] = [], front: string[] = [];
  const trunk = (from: number, to: number) => lines.push(line([[x, from], [x, to]], 'main'));

  // The logo, and the ways into a session out of its sides.
  let y = 146;
  trunk(70, y + 32);
  front.push(logo(x, 1, 76), text('What do you want to do?', 1, 14));
  doors.forEach(({ typed, does, sign }, k) => {
    const to = at(k < 2 ? k : k + 1);
    const out = k === 0 || k === 3 ? 26.5 : 46.5;
    lines.unshift(line([[x + (k < 2 ? -38 : 38), out], [to, out], [to, y - 20]], 'some', 40));
    front.push(`<rect class="card door" x="${to - 87}" y="${y - 26.5}" width="174" height="52"/>`, icon(sign, to - 67, y - 10, 'door'), text(typed, to - 51, y - 6, 'm'), text(does, to - 75, y + 14, 's'));
  });
  front.push(`<rect class="card lit" x="${x - 93}" y="${y - 32.5}" width="186" height="64"/>`, icon('say', x - 71, y - 12, 'lit'), text(talk.typed, x - 54, y - 8, 'm lit'), text(talk.does, x - 79, y + 17, 'b lit'));
  let risk = 0;
  y += 32;
  trunk(y, y + 14);
  y += 14;

  stages.forEach(({ name, typed, parts }) => {
    const top = y;
    trunk(y, y + 14);
    y += 14;
    let left = 0; // where a line on the left that runs beside the trunk ends
    parts.forEach((part) => {
      if (part.is === 'one') {
        const mid = left ? (y + left) / 2 : y + 21;
        const end = Math.max(left, y + 42) + 9;
        trunk(y, part.line === 'risk in' ? mid : end);
        if (part.line === 'risk out') risk = mid;
        if (part.line === 'risk in') { lines.unshift(line([[x + w / 2, risk], [rx, risk], [rx, mid], [x + w / 2, mid]])); front.push(chip('risk tags', (x + w / 2 + rx) / 2, risk), point(rx, (risk + mid) / 2, 'down'), point((x + w / 2 + rx) / 2, mid, 'left')); }
        front.push(card(part, x, mid, w));
        y = end;
        left = 0;
      } else if (part.is === 'fan') {
        const n = part.each.length;
        const wider = n === 4 ? 168 : 176;
        const mid = y + 43;
        const end = mid + 43;
        part.each.forEach(([sign, words], k) => {
          const place = x + (k - (n - 1) / 2) * (wider + 14);
          lines.push(line([[x, y - 4], [x, y + 14], [place, y + 14], [place, end - 14], [x, end - 14], [x, end + 4]], 'main'));
          front.push(small(sign, words, place, mid, wider));
        });
        front.push(text(`${n} agents`, x + (n / 2) * (wider + 14) + 4, mid + 4, 'who'));
        y = end + 4;
        if (part.then) { trunk(y, y + 28); front.push(chip(part.then, x, y + 11, 'on')); y += 28; } else { trunk(y, y + 2); y += 2; }
      } else if (part.is === 'scopes') {
        const row = y + 32;
        const end = row + 54;
        trunk(y - 12, end);
        scopes.forEach((words, k) => {
          if (k !== 2) lines.unshift(line([[x, y - 12], [x, y + 6], [at(k), y + 6], [at(k), row]]));
          if (k > 2) { lines.unshift(line([[at(k), row], [at(k), row + 29], [x, row + 29], [x, row + 47]])); }
          front.push(chip(words, at(k), row, k === 2 ? 'on' : ''));
        });
        front.push(chip('phase after phase', (at(3) + x) / 2, row + 29));
        y = end;
      } else if (part.is === 'wave') {
        const mid = y + 42;
        const home = mid + 32;
        const end = home + (part.tasks.length - 1) * 16 + 28;
        trunk(y - 12, end);
        part.tasks.forEach((words, k) => {
          const place = x - 86 - k * 108; // the nearest comes back first
          const comes = home + k * 16;
          lines.push(line([[x, y - 7], [x, y + 11], [place, y + 11], [place, comes], [x, comes], [x, comes + 18]], 'main'));
          front.push(small('code', words, place, mid, 96), dot(x, comes + 18));
        });
        const said = [[part.name, 'b'], ...wrap(part.says, 48).map((one) => [one, '']), ...(part.then ? [[part.then, 's']] : [])] as [string, string][];
        said.forEach(([one, look], n) => front.push(text(one, x + 36, mid - 13 + n * 19, look)));
        y = end;
      } else if (part.is === 'side') {
        const place = part.right ? right : sx;
        const out = y + 6;
        if (part.ends) {
          trunk(y, y + 28);
          lines.unshift(line([[x, y - 10], [x, y + 8], [place + 66, y + 8]]));
          front.push(chip(part.when, 330, y + 8), ...part.steps.map((step) => card(step, place - 10, y + 8, 180, 40)));
          y += 28;
          return;
        }
        const first = out + 45;
        const last = first + (part.steps.length - 1) * 50;
        const end = last + 39;
        lines.unshift(line([[x, out - 16], [x, out + 2], [place, out + 2], [place, end - 6], [x, end - 6], [x, end + 12]]));
        front.push(chip(part.when, part.right ? (x + w / 2 + place) / 2 - 60 : 372, out + 2), ...part.steps.map((step, k) => card(step, place, first + k * 50, part.right ? 238 : 262)));
        if (part.beside) { left = end; return; }
        const next = end + 18;
        trunk(y, next);
        y = next;
      } else {
        const lanes = [-300, -100, 100, 300].map((by) => x + by) as [number, number, number, number];
        const [, medium, , critical] = lanes;
        const row = y + 27;
        const seats = row + 40;
        const bar = seats + 67;
        const merge = bar + 64;
        lanes.forEach((lane, k) => {
          const { risk: name_, seats: signs_, review } = risks[k] as (typeof risks)[number];
          lines.push(line([[x, y - 18], [x, y], [lane, y], [lane, signs_.length ? seats - 16 : seats + 16]], 'main'));
          signs_.forEach((sign, n) => front.push(seat(sign, lane + (n - (signs_.length - 1) / 2) * 32, seats, 32)));
          lines.push(line(k === 1 || k === 3 ? [[lane, seats + 42], [lane, merge]] : [[lane, seats + 42], [lane, bar + 28], [medium, bar + 28], [medium, merge]], 'main'));
          front.push(chip(name_, lane, row, 'on', 74), text(review.join(' '), lane, seats + 33, 's', 'middle'));
        });
        const [from, to] = [medium - 90, critical + 90];
        front.push(`<rect class="card agent" x="${from}" y="${bar - 18}" width="${to - from}" height="36"/><rect class="in agent" x="${from + 4}" y="${bar - 14}" width="28" height="28"/>`, icon('tool', from + 18, bar, 'agent'), text(repair, (from + to) / 2 + 8, bar + 5, 'name', 'middle'), text('agent', to - 14, bar + 4, 'who agent', 'end'));
        front.push(card(github, medium, merge, 290), card({ who: 'you', sign: 'merge', text: 'Merge it yourself' }, critical, merge, 230));
        y = merge + 22;
      }
    });
    back.push(`<path class="rule" d="M0 ${top + .5}H${x - 24}M${x + 24} ${top + .5}H${W}"/>`);
    front.push(text(name, 1, top + 28, 'h'), text(typed, 1, top + 47, typed.startsWith('/') ? 'm' : 's'));
  });
  return svg('two', W, y, [...back, ...lines, ...front].join(''));
}

function narrow() {
  const [W, x, w] = [342, 171, 326];
  const back: string[] = [], lines: string[] = [], front: string[] = [];
  const trunk = (from: number, to: number) => lines.push(line([[x, from], [x, to]], 'main'));
  const steps = (step: Step, down = 50) => { trunk(y, y + down); front.push(card(step, x, y + 21, w)); y += 50; };
  let y = 66;
  front.push(logo(x, 1, 64));
  trunk(y, y + 14);
  y += 14;
  front.push(`<rect class="card lit" x="${x - w / 2}" y="${y}" width="${w}" height="60"/>`, icon('say', x - w / 2 + 22, y + 21, 'lit'), text(talk.typed, x - w / 2 + 39, y + 25, 'm lit'), text(talk.does, x - w / 2 + 14, y + 47, 'b lit'));
  y += 60;
  const grid = y + 12;
  trunk(y, grid + 118);
  doors.forEach(({ typed, does, sign }, k) => {
    const [from, to] = [k % 2 ? x + 7 : x - w / 2, grid + Math.floor(k / 2) * 58];
    lines.unshift(line([[x, to + 26], [k % 2 ? from : from + 156, to + 26]]));
    front.push(`<rect class="card door" x="${from}" y="${to}" width="156" height="52"/>`, icon(sign, from + 18, to + 18, 'door'), text(typed, from + 33, to + 22, 'm'), text(does, from + 10, to + 41, 's'));
  });
  y = grid + 118;

  stages.forEach(({ name, typed, parts }) => {
    const top = y;
    trunk(y, y + 30);
    back.push(`<path class="rule" d="M0 ${top + .5}H${x - 14}M${x + 14} ${top + .5}H${W}"/>`);
    front.push(text(name, 8, top + 28, 'h'), text(typed, W - 10, top + 27, typed.startsWith('/') ? 'm' : 's', 'end'));
    trunk(y, y + 44);
    y += 44;
    for (const part of parts) {
      if (part.is === 'one') steps(part, part.line === 'risk in' ? 30 : 50);
      else if (part.is === 'fan') {
        const rows = part.each.length / 2;
        const end = y + 18 + rows * 38 + 18;
        [x - 82, x + 82].forEach((place) => lines.push(line([[x, y - 10], [x, y + 8], [place, y + 8], [place, end - 14], [x, end - 14], [x, end + 4]], 'main')));
        part.each.forEach(([sign, words], k) => front.push(small(sign, words, x + (k % 2 ? 82 : -82), y + 36 + Math.floor(k / 2) * 38, 158)));
        front.push(text(`${part.each.length} agents`, W - 10, y + 12, 'who', 'end'));
        y = end + 4;
        if (part.then) { trunk(y, y + 28); front.push(chip(part.then, x, y + 11, 'on')); y += 28; } else { trunk(y, y + 4); y += 4; }
      } else if (part.is === 'scopes') {
        const rows = [[0, 1], [2], [3, 4]];
        trunk(y, y + 86);
        rows.forEach((row, n) => row.forEach((k, m) => front.push(chip(scopes[k] as string, row.length > 1 ? x + (m ? 82 : -82) : x, y + 7 + n * 27, k === 2 ? 'on' : ''))));
        [7, 61].forEach((down) => lines.unshift(line([[x - 82, y + down], [x + 82, y + down]])));
        y += 86;
      } else if (part.is === 'wave') {
        const mid = y + 48;
        const home = mid + 34;
        const said = [[part.name, 'b'], ...wrap(part.says, 20).map((one) => [one, '']), ...(part.then ? wrap(part.then, 25).map((one) => [one, 's']) : [])] as [string, string][];
        const end = Math.max(home + (part.tasks.length - 1) * 16 + 28, y + 12 + said.length * 18);
        trunk(y - 14, end);
        part.tasks.forEach((_, k) => {
          const place = x - 48 - k * 50;
          const comes = home + k * 16;
          lines.push(line([[x, y - 7], [x, y + 11], [place, y + 11], [place, comes], [x, comes], [x, comes + 18]], 'main'));
          front.push(seat('code', place, mid, 36), dot(x, comes + 18));
        });
        said.forEach(([one, look], n) => front.push(text(one, x + 20, y + 20 + n * 18, look)));
        y = end;
      } else if (part.is === 'side') {
        const [first] = part.steps;
        // One that ends is no step of the way down: it is only named.
        if (part.ends && first) { trunk(y, y + 28); front.push(chip(`${part.when}: you ${first.text.toLowerCase()}`, x, y + 8)); y += 28; continue; }
        // The solid line goes past, the dashed one through the cards.
        const end = y + 40 + part.steps.length * 48;
        lines.push(line([[x, y - 12], [x, y + 6], [16, y + 6], [16, end - 8], [x, end - 8], [x, end + 10]], 'main', 18));
        lines.unshift(line([[x, y - 12], [x, end + 10]]));
        front.push(chip(part.when, x + 14, y + 19));
        part.steps.forEach((step, k) => front.push(card(step, x + 18, y + 53 + k * 48, 290).replace('class="card ', 'class="card maybe ')));
        y = end + 10;
      } else {
        const lanes = [-123, -41, 41, 123].map((by) => x + by) as [number, number, number, number];
        const [first, , , last] = lanes;
        const row = y + 26;
        const seats = row + 34;
        const bar = seats + 78;
        const merge = bar + 60;
        lanes.forEach((lane, k) => {
          const { risk, seats: signs_, review } = risks[k] as (typeof risks)[number];
          lines.push(line([[x, y - 18], [x, y], [lane, y], [lane, signs_.length ? seats - 12 : seats + 14]], 'main', 18));
          signs_.forEach((sign, n) => front.push(seat(sign, lane + (n - (signs_.length - 1) / 2) * 25, seats, 24)));
          front.push(chip(risk, lane, row, 'on', 66), text(review[0], lane, seats + 28, 's', 'middle'), text(review[1], lane, seats + 42, 's', 'middle'));
          lines.push(line([[lane, seats + 52], [lane, merge]], 'main'));
        });
        front.push(`<rect class="card agent" x="${first + 45}" y="${bar - 22}" width="${last - first - 8}" height="44"/>`, icon('tool', first + 64, bar, 'agent'), text('Findings are checked, repaired,', first + 82, bar - 3, 's ink'), text('and reviewed again', first + 82, bar + 13, 's ink'));
        front.push(card({ ...github, more: 'With the review gate on' }, x - 41, merge, 244, 52), `<rect class="card you" x="${last - 36}" y="${merge - 26}" width="76" height="52"/>`, text('You', last + 2, merge - 3, 'name you', 'middle'), text('merge', last + 2, merge + 14, 'name you', 'middle'));
        y = merge + 28;
      }
    }
  });
  return svg('one', W, y, [...back, ...lines, ...front].join(''));
}

/** The picture around the list that says the same. */
export const way = (list: string) => `<figure class="way"><div class="hear">${list}</div>${wide()}${narrow()}</figure>`;
