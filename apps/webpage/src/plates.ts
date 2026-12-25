// The geometry of the six plates (Why.astro). A plate is a square of metal seen from above, with a round opening in its middle and a mouth to the front,
// curved like the two walls of the logo. u runs along its right front edge, v along its left one, both from -50 to 50; up is a height in pixels.
export type Point = readonly [u: number, v: number];

export const W = 212, Q = 88, EDGE = 14; // half the width and half the height of a plate, and how thick it is
const HOLE = 5.6, NECK = 2.7; // from the middle, where the corners of a plate are at 50

const at = ([u, v]: Point, up = 0) => [((u - v) / 100) * W, ((u + v) / 100) * Q - up] as const;
const text = (points: readonly Point[], up = 0) => points.map((p) => at(p, up).map((n) => +n.toFixed(1)).join(' ')).join('L');
/** From the screen's own directions, x to the right and z to the front, to u and v. */
export const xz = (x: number, z: number): Point => [z + x, z - x];

/** The same corners, each cut round; every corner may have its own radius. */
export const shape = (corners: readonly (readonly [...Point, number?])[], all = 0) => corners.flatMap(([u, v, r = all], k): Point[] => {
  if (!r) return [[u, v]];
  const [a, b] = [corners.at(k - 1)!, corners[(k + 1) % corners.length]!].map(([u2, v2]): Point => {
    const far = Math.min(r / Math.hypot(u2 - u, v2 - v), 0.5);
    return [u + (u2 - u) * far, v + (v2 - v) * far];
  });
  return Array.from({ length: 7 }, (_, n) => n / 6).map((t) => [0, 1].map((i) => (1 - t) ** 2 * a![i]! + 2 * t * (1 - t) * [u, v][i]! + t * t * b![i]!) as unknown as Point);
});

/** A solid of the outline: its top, and the walls that look at us, those that look to the left apart from those that look to the right. With a height below 0 it is a pit. */
export function solid(points: readonly Point[], height: number, from = 0, inner?: (p: Point) => boolean) {
  const turn = points.reduce((sum, [u, v], k) => { const [u2, v2] = points[(k + 1) % points.length]!; return sum + u * v2 - u2 * v; }, 0) * height > 0 ? 1 : -1;
  const walls = { left: '', right: '', inner: '' };
  points.forEach((p, k) => {
    const next = points[(k + 1) % points.length]!;
    const [x, y] = at(p), [x2, y2] = at(next);
    if ((x2 - x) * turn >= 0) return; // looks away from us
    walls[inner?.(p) && inner(next) ? 'inner' : (y2 - y) * turn < 0 ? 'left' : 'right'] += `M${text([p, next], from + height)}L${text([next, p], from)}Z`;
  });
  return { top: `M${text(points, from + height)}Z`, foot: `M${text(points, from)}Z`, ...walls };
}
export const box = (u: number, v: number, w: number, d: number, r = 0) => shape([[u, v], [u + w, v], [u + w, v + d], [u, v + d]], r);
export const disc = (u: number, v: number, r: number, n = 40) => Array.from({ length: n }, (_, k): Point => [u + r * Math.cos((k / n) * 2 * Math.PI), v + r * Math.sin((k / n) * 2 * Math.PI)]);
export const line = (points: readonly Point[], up = 0) => `M${text(points, up)}`;

const corner = (x: number, z: number, r: number) => [...xz(x, z), r] as const;
const start = Math.asin(NECK / HOLE);
const arc = Array.from({ length: 25 }, (_, k) => { const a = start + (k / 24) * 2 * (Math.PI - start); return corner(HOLE * Math.sin(a), HOLE * Math.cos(a), 0); });
/** The plate with its mouth, and the one at the base, which is closed. The two halves of the top are for the shadow of the plate above. */
const cut = (outline: readonly Point[], inner?: (p: Point) => boolean) => ({
  ...solid(outline, EDGE, -EDGE, inner),
  bevel: solid(outline, 3, -3, inner),
  halves: [-1, 1].map((side) => `M${text(outline.filter(([u, v]) => (u - v) * side >= -0.01))}Z`),
});
export const open = cut(shape([corner(-NECK, 20, 16), corner(-10, 40, 2.5), corner(-50, 0, 5), corner(0, -50, 5), corner(50, 0, 5), corner(10, 40, 2.5), corner(NECK, 20, 16), ...arc]), ([u, v]) => Math.abs(u - v) < 19.4 && u + v < 78);
export const closed = cut(shape([[50, 50], [-50, 50], [-50, -50], [50, -50]], 5));
export const socket = solid(disc(0, 0, HOLE * Math.SQRT2), -11);

/** The field in the metal: rings that are round at the opening and a little square, as the plate is, at its edge. */
export const rings = Array.from({ length: 12 }, (_, k) => {
  const t = (k + 1) / 12, r = HOLE + 31 * t ** 1.3, n = 2 - 0.26 * t, many = 28 + 3 * k;
  return line(Array.from({ length: many }, (_, i) => {
    const a = (i / many) * 2 * Math.PI, x = Math.sin(a), z = Math.cos(a), far = r / (Math.abs(x) ** n + Math.abs(z) ** n) ** (1 / n);
    return xz(x * far, z * far);
  })) + 'Z';
}).join('');
