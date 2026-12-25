// The geometry of the six plates (Why.astro). A plate is a square of metal seen from above.
// u runs along its left front edge, v along its right one, both from -50 to 50; up is a height in pixels.
export type Point = readonly [u: number, v: number];

export const W = 212, Q = 80, EDGE = 10; // half the width and half the height of a plate, and how thick it is

const at = ([u, v]: Point, up = 0) => [((u - v) / 100) * W, ((u + v) / 100) * Q - up] as const;
const text = (points: readonly Point[], up = 0) => points.map((p) => at(p, up).map((n) => +n.toFixed(1)).join(' ')).join('L');
const line = (points: readonly Point[], up = 0) => `M${text(points, up)}`;

/** A rectangle with round corners. */
export const box = (u: number, v: number, w: number, d: number, r: number): Point[] => ([[u + w, v + d, 0], [u, v + d, 1], [u, v, 2], [u + w, v, 3]] as const).flatMap(([cu, cv, turn]) => Array.from({ length: 9 }, (_, n): Point => {
  const a = (turn + n / 8) * (Math.PI / 2), [su, sv] = [cu > u ? -1 : 1, cv > v ? -1 : 1];
  return [cu + su * r + r * Math.cos(a), cv + sv * r + r * Math.sin(a)];
}));

/** A slab: its top, the wall that looks at us, its place on the ground, and the two halves of the top for the shadow of the plate above. The outline goes round clockwise. */
export const slab = (outline: readonly Point[], height: number, from = 0) => ({
  top: `${line(outline, from + height)}Z`,
  foot: `${line(outline, from)}Z`,
  wall: outline.map((p, k) => [p, outline[(k + 1) % outline.length]!] as const).filter(([p, next]) => at(next)[0] < at(p)[0]).map(([p, next]) => `${line([p, next], from + height)}L${text([next, p], from)}Z`).join(''),
  halves: [-1, 1].map((side) => `${line(outline.filter(([u, v]) => (u - v) * side >= -0.01), from + height)}Z`),
});
