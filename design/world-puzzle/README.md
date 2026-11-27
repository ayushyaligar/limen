# World Puzzle — Limen's chosen theme

Chosen 27 Nov 2026. Mock-ups and the clickable prototype live on the design canvas:
https://claude.ai/artifact/MhUYX7162YRasbtDHk1iXU (boards 11 and 11b).

## Concept
The world is a jigsaw. Countries are pieces.
- Orange pieces: shortlisted countries (colour ramp shows the active view: opportunity / salary / demand / affordability)
- Cream piece: home (the student's starting point)
- Missing (sage) pieces: skill gaps. Learning a skill "finds" the piece and it snaps into place.
- Destination piece carries the Limen doorway (arch) motif.

## Tokens
| Token | Hex | Use |
|---|---|---|
| ground | #9AA08C | page background (grainy sage) |
| land-0/1/2 | #161B14 / #202719 / #2C3424 | camo land texture |
| ink | #1E2419 | dark panels, text on light |
| paper | #E8E2D0 | light panels, text on dark |
| seam | #8C8650 | jigsaw lines, dividers |
| accent | #C97A3A | primary actions, shortlist |
| found | #C9C48E | placed skill pieces |
| ramp (low→high) | #5E4630 #8A5C34 #B56E38 #E58C46 | map values |
| chart extra | #7E8C66 #D9B44A | other series |

Type: Archivo, wide cut (`font-stretch: 125%`), caps with 0.14–0.26em tracking for labels and headings; normal width for body text.

## Files
- `togeo.js` — world-atlas TopoJSON → land.geojson / borders.geojson (`npm i world-atlas@2 topojson-client@3`)
- `make_puzzle.py` — static mock-up image (Miller projection, camo land, jigsaw seams, highlighted pieces)
- `make_puzzle_base.py` — base map without highlights + `pieces.json` (clip-path outlines of interactive pieces)
- `build_interactive.py` — generates the clickable prototype board
- Images: `puzzle.jpg` (mock-up), `puzzle_base.jpg` (interactive base)

## For the real build (Phase 1)
Pieces become real country outlines instead of grid cells; colours come from CSS variables; motion uses transform/opacity only (lift on hover, spring snap `cubic-bezier(.2,1.5,.4,1)`).
