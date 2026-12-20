// Builds src/data/world-map.json for the World Puzzle map: real country
// outlines with jigsaw knobs cut into their borders, so neighbours interlock
// like puzzle pieces.
//
// The trick: in TopoJSON a border between two countries is stored ONCE (an
// "arc") and both countries point to it. Bend that arc into a knob and one
// country gets a tab while its neighbour gets the matching hole, so the
// pieces always fit. Countries with no land neighbours (islands like
// Australia or the UK) get knobs cut inward into their coast instead.
//
// Knobs are drawn in screen space (pixels) so they all look the same size,
// then converted back to longitude/latitude so d3 can draw the map as usual.
//
// Output (1000-wide SVG space, Miller projection):
//   land       one outline of all land (coast highlight)
//   countries  [{ code, name, d, cx, cy, area }]: path + centre/area of the
//              largest landmass (for labels, markers, small-country dots)
//
// Usage (from apps/web):
//   npm i -D world-atlas@2 topojson-client@3 topojson-simplify@3 d3-geo@3 d3-geo-projection@4 i18n-iso-countries@7
//   node scripts/build-world-map.mjs

import { readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";

import { geoContains, geoPath } from "d3-geo";
import { geoMiller } from "d3-geo-projection";
import countriesLib from "i18n-iso-countries";
import { feature, merge } from "topojson-client";
import { presimplify, simplify } from "topojson-simplify";

const require = createRequire(import.meta.url);
const raw = JSON.parse(readFileSync(require.resolve("world-atlas/countries-50m.json"), "utf8"));

const WIDTH = 1000;
const ANTARCTICA = "010";

// Simplify first (~85% fewer points, invisible at this size). The result has
// plain [lon, lat] arcs, which is what we edit below.
const topo = simplify(presimplify(raw), 0.05);
topo.arcs = topo.arcs.map((arc) => arc.map(([lon, lat]) => [lon, lat]));
const geoms = topo.objects.countries.geometries.filter((g) => g.id !== ANTARCTICA);
topo.objects.countries.geometries = geoms;

const projection = geoMiller().fitWidth(WIDTH, feature(topo, topo.objects.countries));
const path = geoPath(projection);
const [[, y0], [, y1]] = path.bounds(feature(topo, topo.objects.countries));
const [tx, ty] = projection.translate();
projection.translate([tx, ty - y0]);
const HEIGHT = Math.ceil(y1 - y0);

// ---------------------------------------------------------------- knob shape
// Profile along an edge (u = 0..1 along it, v = bulge), same as the mock-ups.
const KNOB = [
  [0, 0], [0.36, 0], [0.41, 0.05], [0.37, 0.15], [0.38, 0.25], [0.45, 0.31],
  [0.55, 0.31], [0.62, 0.25], [0.63, 0.15], [0.59, 0.05], [0.64, 0], [1, 0],
];

function chaikin(pts, rounds = 2) {
  for (let r = 0; r < rounds; r++) {
    const out = [pts[0]];
    for (let k = 0; k < pts.length - 1; k++) {
      const [a, b] = [pts[k], pts[k + 1]];
      out.push([0.75 * a[0] + 0.25 * b[0], 0.75 * a[1] + 0.25 * b[1]]);
      out.push([0.25 * a[0] + 0.75 * b[0], 0.25 * a[1] + 0.75 * b[1]]);
    }
    out.push(pts[pts.length - 1]);
    pts = out;
  }
  return pts;
}

/** Knob from screen point a to b, bulging to `side` (+1 / -1), in screen px. */
function knob(a, b, side) {
  const [ux, uy] = [b[0] - a[0], b[1] - a[1]];
  const len = Math.hypot(ux, uy);
  const [nx, ny] = [-uy / len, ux / len];
  return chaikin(KNOB.map(([u, v]) => [a[0] + ux * u + nx * v * len * side, a[1] + uy * u + ny * v * len * side]));
}

function hash(n) {
  let h = Math.imul(n ^ 0x9e3779b9, 0x85ebca6b);
  h ^= h >>> 13;
  return (Math.imul(h, 0xc2b2ae35) >>> 0) / 4294967296;
}

/**
 * Cut knobs into one arc. `at` = fractions along the arc where knobs go;
 * `sideFor(k, a, b)` picks each knob's direction. Returns the new arc, or the
 * old one if it's too short or too close to the 180° line (where the map wraps).
 */
function cutKnobs(arc, at, sideFor, maxWindow) {
  if (arc.some(([lon]) => Math.abs(lon) > 175)) return { arc, cut: 0 };
  const scr = arc.map((p) => projection(p));
  const cum = [0];
  for (let k = 1; k < scr.length; k++) cum.push(cum[k - 1] + Math.hypot(scr[k][0] - scr[k - 1][0], scr[k][1] - scr[k - 1][1]));
  const total = cum[cum.length - 1];
  const window = Math.min(maxWindow, (total / at.length) * 0.8);
  if (window < 9) return { arc, cut: 0 };

  const pointAt = (dist) => {
    let k = 1;
    while (k < cum.length - 1 && cum[k] < dist) k++;
    const t = (dist - cum[k - 1]) / (cum[k] - cum[k - 1] || 1);
    return [scr[k - 1][0] + (scr[k][0] - scr[k - 1][0]) * t, scr[k - 1][1] + (scr[k][1] - scr[k - 1][1]) * t];
  };

  const out = [];
  let k = 0;
  at.forEach((frac, n) => {
    const [from, to] = [frac * total - window / 2, frac * total + window / 2];
    while (k < scr.length && cum[k] < from) out.push(scr[k++]);
    const [a, b] = [pointAt(from), pointAt(to)];
    out.push(...knob(a, b, sideFor(n, a, b)));
    while (k < scr.length && cum[k] <= to) k++;
  });
  while (k < scr.length) out.push(scr[k++]);
  // Keep the arc's exact endpoints so neighbouring arcs still join up.
  out[0] = scr[0];
  out[out.length - 1] = scr[scr.length - 1];
  const lonLat = out.map((p) => projection.invert(p));
  lonLat[0] = arc[0];
  lonLat[lonLat.length - 1] = arc[arc.length - 1];
  return { arc: lonLat, cut: at.length };
}

// Unedited arcs and areas, for the safety check at the end.
const originalArcs = topo.arcs.slice();
const before = geoms.map((g) => path.area(feature(topo, g)));

// ---------------------------------------------------------------- which arcs are borders
const ringsOf = (g) => (g.type === "Polygon" ? g.arcs : g.type === "MultiPolygon" ? g.arcs.flat() : []);
const users = new Map(); // arc index -> set of country indices
geoms.forEach((g, gi) => {
  for (const ring of ringsOf(g)) {
    for (const ref of ring) {
      const idx = ref < 0 ? ~ref : ref;
      if (!users.has(idx)) users.set(idx, new Set());
      users.get(idx).add(gi);
    }
  }
});
const screenLength = (arc) => {
  let L = 0;
  for (let k = 1; k < arc.length; k++) {
    const [a, b] = [projection(arc[k - 1]), projection(arc[k])];
    L += Math.hypot(b[0] - a[0], b[1] - a[1]);
  }
  return L;
};

// 1. Borders between two countries: knobs that interlock.
const knobsPerCountry = new Map();
for (const [idx, who] of users) {
  if (who.size !== 2) continue;
  const L = screenLength(topo.arcs[idx]);
  if (L < 13) continue;
  const n = L < 70 ? 1 : L < 160 ? 2 : 3;
  const at = Array.from({ length: n }, (_, k) => (k + 0.5) / n);
  const { arc, cut } = cutKnobs(topo.arcs[idx], at, (k) => (hash(idx * 7 + k) < 0.5 ? 1 : -1), 34);
  topo.arcs[idx] = arc;
  if (cut) for (const gi of who) knobsPerCountry.set(gi, (knobsPerCountry.get(gi) ?? 0) + cut);
}

// 2. Bigger countries with no knob yet (Australia, Japan...): cut small notches
//    inward into the longest stretch of coast, so they still read as pieces.
//    Kept small: a knob replaces the stretch of coast it sits on.
geoms.forEach((g, gi) => {
  if (knobsPerCountry.get(gi)) return;
  const f = feature(topo, g);
  if (path.area(f) < 400) return; // small islands keep their real coast
  const coast = ringsOf(g)
    .flat()
    .map((ref) => (ref < 0 ? ~ref : ref))
    .filter((idx) => users.get(idx).size === 1)
    .map((idx) => ({ idx, L: screenLength(topo.arcs[idx]) }))
    .filter((c) => c.L >= 25)
    .sort((a, b) => b.L - a.L)
    .slice(0, 2);
  for (const { idx, L } of coast) {
    const n = L < 120 ? 1 : 2;
    const at = Array.from({ length: n }, (_, k) => (k + 0.5) / n);
    // Point the knob whichever way lands inside the country (a notch, not a tab into the sea).
    const inward = (k, a, b) => {
      const mid = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
      const [ux, uy] = [b[0] - a[0], b[1] - a[1]];
      const len = Math.hypot(ux, uy);
      const probe = [mid[0] + (-uy / len) * len * 0.2, mid[1] + (ux / len) * len * 0.2];
      return geoContains(f, projection.invert(probe)) ? 1 : -1;
    };
    topo.arcs[idx] = cutKnobs(topo.arcs[idx], at, inward, 16).arc;
  }
});

// 3. Safety check. On a tiny country (Lesotho) a knob can cross the far side
//    of its own outline; the ring then winds the wrong way and d3 reads it as
//    "the whole world except this country". Any country whose area blew up or
//    collapsed gets its original borders back (its neighbours lose that knob too).
const mapArea = WIDTH * HEIGHT;
let restored = 0;
for (let pass = 0; pass < 5; pass++) {
  let changed = false;
  geoms.forEach((g, gi) => {
    const area = path.area(feature(topo, g));
    const ok = area < mapArea * 0.5 && area > before[gi] * 0.5 && area < before[gi] * 2 + 5;
    if (ok) return;
    for (const ref of ringsOf(g).flat()) {
      const idx = ref < 0 ? ~ref : ref;
      if (topo.arcs[idx] !== originalArcs[idx]) {
        topo.arcs[idx] = originalArcs[idx];
        changed = true;
        restored++;
      }
    }
  });
  if (!changed) break;
}

// ---------------------------------------------------------------- output
const draw = geoPath(projection).digits(1);
const countries = geoms
  .map((g) => {
    const f = feature(topo, g);
    const code = g.id ? countriesLib.numericToAlpha2(g.id) : undefined;
    const polys = f.geometry.type === "Polygon" ? [f.geometry.coordinates] : f.geometry.coordinates;
    let best = { area: -1, c: [0, 0] };
    for (const coordinates of polys) {
      const poly = { type: "Polygon", coordinates };
      const area = path.area(poly);
      if (area > best.area) best = { area, c: path.centroid(poly) };
    }
    return {
      code: code ?? null,
      name: g.properties?.name ?? "",
      d: draw(f),
      cx: Math.round(best.c[0] * 10) / 10,
      cy: Math.round(best.c[1] * 10) / 10,
      area: Math.round(best.area),
    };
  })
  .filter((c) => c.d);

const land = draw(merge(topo, geoms));
writeFileSync(
  process.env.OUT ?? new URL("../src/data/world-map.json", import.meta.url),
  JSON.stringify({ width: WIDTH, height: HEIGHT, land, countries }),
);
const totalKnobs = [...knobsPerCountry.values()].reduce((a, b) => a + b, 0) / 2;
console.log(`${countries.length} countries, ${WIDTH}x${HEIGHT}, ~${Math.round(totalKnobs)} border knobs, ${restored} arcs restored`);
