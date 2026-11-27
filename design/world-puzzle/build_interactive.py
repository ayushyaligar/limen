"""Builds PuzzlePlay.dc.html: the clickable World Puzzle prototype."""
import json

P = json.load(open("/home/claude/mapgen/pieces.json"))
OUT = "/mnt/user-data/outputs/artifacts/a79d7f8c/project/PuzzlePlay.dc.html"


def lab(x, y, txt, land):
    base = ("font-size: 15px; font-weight: 700; letter-spacing: 0.14em; color: #E8E2D0; text-shadow: 0 1px 2px rgba(10,12,8,0.6)"
            if land else "font-size: 12px; font-weight: 600; letter-spacing: 0.26em; line-height: 1.5; color: #2A2F24")
    return (f'<span style="position: absolute; left: {x}px; top: {y}px; transform: translate(-50%, -50%); '
            f'text-align: center; white-space: nowrap; pointer-events: none; {base}">{txt}</span>')


labels = "\n".join([
    lab(168, 296, "NORTH<br>AMERICA", True), lab(286, 392, "SOUTH<br>AMERICA", True), lab(636, 140, "EUROPE", True),
    lab(600, 372, "AFRICA", True), lab(780, 172, "ASIA", True), lab(1022, 452, "AUSTRALIA", True),
    lab(362, 300, "ATLANTIC<br>OCEAN", False), lab(78, 430, "PACIFIC<br>OCEAN", False),
    lab(760, 500, "INDIAN<br>OCEAN", False), lab(1128, 356, "PACIFIC<br>OCEAN", False)])

g = P["germany"]

HTML = r'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>World Puzzle, clickable prototype</title>
<script src="./support.js"></script>
</head>
<body>
<x-dc>
<helmet>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@62..125,400..800&display=swap" rel="stylesheet">
<style>
body{margin:0}
a{color:#1E2419}a:hover{color:#A85E26}
.ground{background:#9AA08C url(/_blob/cd2e140a7aaee77ae1310bc6674d33f1) 0 0 / 1200px 760px no-repeat}
.hit{position:absolute;background:transparent;border:0;padding:0;cursor:pointer;border-radius:10px}
.hit:focus-visible{outline:2px dashed #E8E2D0;outline-offset:2px}
.chip:focus-visible,.act:focus-visible{outline:2px solid #C97A3A;outline-offset:2px}
</style>
</helmet>
<div class="ground" style="width: 1200px; height: 760px; position: relative; overflow: hidden; color: #1E2419; font-family: 'Archivo', sans-serif; font-stretch: 125%">
<nav style="position: absolute; left: 32px; right: 32px; top: 0; height: 40px; display: flex; align-items: center; justify-content: space-between; z-index: 3">
<span style="font-weight: 800; font-size: 18px; letter-spacing: 0.22em">LIMEN</span>
<div style="display: flex; gap: 26px; font-size: 12px; font-weight: 600; letter-spacing: 0.18em"><a href="#" style="text-decoration: none; border-bottom: 2px solid #1E2419">MAP</a><a href="#" style="text-decoration: none">COMPARE</a><a href="#" style="text-decoration: none">SKILLS</a><a href="#" style="text-decoration: none">ASK LIMEN</a></div>
<span style="font-size: 11px; font-weight: 700; letter-spacing: 0.18em; background: #1E2419; color: #E8E2D0; padding: 5px 10px">PROTOTYPE · CLICK THE PIECES</span>
</nav>
__LABELS__
<sc-for list="{{pieces}}" as="p" hint-placeholder-count="9">
<div style="position: absolute; left: 0; top: 0; width: 1200px; height: 760px; pointer-events: none; background: rgba(10,12,8,0.55); clip-path: path('{{p.d}}'); transform: {{p.shadowT}}; transition: transform 420ms ease"></div>
<div style="position: absolute; left: 0; top: 0; width: 1200px; height: 760px; pointer-events: none; clip-path: path('{{p.d}}'); background: {{p.fill}}; opacity: {{p.opacity}}; transform: {{p.transform}}; transition: transform 420ms cubic-bezier(.2,1.5,.4,1), background 500ms ease, opacity 300ms ease"></div>
<sc-if value="{{p.pinned}}" hint-placeholder-val="{{ false }}">
<span style="position: absolute; left: {{p.pinX}}px; top: {{p.pinY}}px; width: 18px; height: 18px; border-radius: 50%; background: #E8E2D0; border: 2px solid #1E2419; box-sizing: border-box; display: flex; align-items: center; justify-content: center; font-size: 11px; font-weight: 800; pointer-events: none; transform: {{p.transform}}; transition: transform 420ms cubic-bezier(.2,1.5,.4,1)">✓</span>
</sc-if>
<button class="hit" aria-label="{{p.label}}" aria-pressed="{{p.selected}}" onClick="{{p.pick}}" onMouseEnter="{{p.enter}}" onMouseLeave="{{p.leave}}" style="left: {{p.bx}}px; top: {{p.by}}px; width: 62px; height: 62px"></button>
</sc-for>
<svg width="22" height="34" viewBox="0 0 22 34" aria-hidden="true" style="position: absolute; left: __GX__px; top: __GY__px; pointer-events: none; transform: {{archTransform}}; transition: transform 420ms cubic-bezier(.2,1.5,.4,1)"><path d="M0 11 A11 11 0 0 1 22 11 V34 H0 Z" fill="#1E2419"></path><rect x="8" y="27" width="6" height="7" fill="{{archStep}}"></rect></svg>
<div style="position: absolute; left: 32px; top: 600px; width: 300px; height: 144px; box-sizing: border-box; padding: 14px 18px; background: #E8E2D0; display: flex; flex-direction: column; gap: 10px">
<span style="font-size: 11px; font-weight: 700; letter-spacing: 0.22em">VIEW THE WORLD BY</span>
<div style="display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 6px">
<sc-for list="{{layers}}" as="l" hint-placeholder-count="4">
<button class="chip" aria-pressed="{{l.on}}" onClick="{{l.pick}}" style="font-family: 'Archivo', sans-serif; font-stretch: 125%; font-size: 10px; font-weight: 700; letter-spacing: 0.14em; padding: 8px 6px; border: 1.5px solid #1E2419; cursor: pointer; background: {{l.bg}}; color: {{l.fg}}; transition: background 200ms">{{l.name}}</button>
</sc-for>
</div>
<div style="display: flex; align-items: center; gap: 6px; font-size: 9px; font-weight: 600; letter-spacing: 0.14em; color: #4A4F40">LOW<span style="width: 18px; height: 10px; background: #5E4630"></span><span style="width: 18px; height: 10px; background: #8A5C34"></span><span style="width: 18px; height: 10px; background: #B56E38"></span><span style="width: 18px; height: 10px; background: #E58C46"></span>HIGH · SAMPLE DATA</div>
</div>
<div style="position: absolute; left: 348px; top: 600px; width: 560px; height: 144px; box-sizing: border-box; padding: 14px 20px; background: #1E2419; color: #E8E2D0">
<sc-if value="{{isCountry}}" hint-placeholder-val="{{ true }}">
<div style="display: flex; gap: 22px; height: 100%">
<div style="display: flex; flex-direction: column; justify-content: space-between; width: 150px">
<span style="font-size: 15px; font-weight: 800; letter-spacing: 0.16em">{{c.upper}}</span>
<span style="font-size: 50px; font-weight: 800; line-height: 0.9; color: {{c.color}}">{{c.big}}</span>
<span style="font-size: 9px; font-weight: 600; letter-spacing: 0.16em; color: #9AA08C">{{layerUpper}} · SAMPLE</span>
</div>
<div style="flex: 1; display: flex; flex-direction: column; gap: 9px; font-stretch: 100%">
<div style="display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; font-size: 12px">
<span style="display: flex; flex-direction: column; gap: 2px"><span style="font-size: 9px; font-weight: 700; letter-spacing: 0.14em; color: #9AA08C; font-stretch: 125%">MEDIAN PAY</span>{{c.salary}}</span>
<span style="display: flex; flex-direction: column; gap: 2px"><span style="font-size: 9px; font-weight: 700; letter-spacing: 0.14em; color: #9AA08C; font-stretch: 125%">JOB DEMAND</span>{{c.demand}}</span>
<span style="display: flex; flex-direction: column; gap: 2px"><span style="font-size: 9px; font-weight: 700; letter-spacing: 0.14em; color: #9AA08C; font-stretch: 125%">COST VS BUDGET</span>{{c.cost}}</span>
</div>
<div style="display: flex; gap: 6px; flex-wrap: wrap; font-size: 11px">
<sc-for list="{{c.skills}}" as="s" hint-placeholder-count="4">
<span style="padding: 3px 8px; border: 1.5px solid {{s.border}}; color: {{s.color}}; background: {{s.bg}}">{{s.text}}</span>
</sc-for>
</div>
<button class="act" onClick="{{toggleShortlist}}" style="align-self: flex-start; font-family: 'Archivo', sans-serif; font-stretch: 125%; font-size: 10px; font-weight: 700; letter-spacing: 0.16em; padding: 8px 14px; cursor: pointer; border: 1.5px solid #C97A3A; background: {{c.btnBg}}; color: {{c.btnFg}}">{{c.btnText}}</button>
</div>
</div>
</sc-if>
<sc-if value="{{isSkill}}" hint-placeholder-val="{{ false }}">
<div style="display: flex; flex-direction: column; gap: 8px; height: 100%">
<span style="font-size: 10px; font-weight: 700; letter-spacing: 0.22em; color: #C97A3A">{{k.kicker}}</span>
<span style="font-size: 22px; font-weight: 800; letter-spacing: 0.08em">{{k.upper}}</span>
<span style="font-size: 13px; font-stretch: 100%; line-height: 1.45; color: #B9BCA8">{{k.text}}</span>
<button class="act" onClick="{{learn}}" style="align-self: flex-start; margin-top: auto; font-family: 'Archivo', sans-serif; font-stretch: 125%; font-size: 10px; font-weight: 700; letter-spacing: 0.16em; padding: 8px 14px; cursor: pointer; border: 1.5px solid #C97A3A; background: {{k.btnBg}}; color: {{k.btnFg}}">{{k.btnText}}</button>
</div>
</sc-if>
<sc-if value="{{isHome}}" hint-placeholder-val="{{ false }}">
<div style="display: flex; flex-direction: column; gap: 8px">
<span style="font-size: 10px; font-weight: 700; letter-spacing: 0.22em; color: #C97A3A">YOUR STARTING PIECE</span>
<span style="font-size: 22px; font-weight: 800; letter-spacing: 0.08em">HOME · INDIA</span>
<span style="font-size: 13px; font-stretch: 100%; line-height: 1.45; color: #B9BCA8">Degree: B.E. CSE · Skills: Python, SQL, React · Budget: ₹35 lakh. Every score on the map is measured against this profile.</span>
</div>
</sc-if>
</div>
<div style="position: absolute; left: 924px; top: 600px; width: 244px; height: 144px; box-sizing: border-box; padding: 14px 18px; background: #E8E2D0; display: flex; flex-direction: column; gap: 8px">
<span style="font-size: 11px; font-weight: 700; letter-spacing: 0.22em">YOUR PUZZLE</span>
<span style="display: flex; justify-content: space-between; font-size: 12px; font-stretch: 100%"><span>Shortlisted countries</span><b>{{shortCount}}</b></span>
<span style="display: flex; justify-content: space-between; font-size: 12px; font-stretch: 100%"><span>Missing pieces found</span><b>{{foundText}}</b></span>
<div style="display: flex; gap: 4px; margin-top: 2px">
<sc-for list="{{progress}}" as="q" hint-placeholder-count="6">
<span style="flex: 1; height: 10px; background: {{q.bg}}; border: 1.5px solid #1E2419; transition: background 400ms"></span>
</sc-for>
</div>
<span style="font-size: 10px; font-stretch: 100%; color: #4A4F40; line-height: 1.35">{{hint}}</span>
</div>
</div>
</x-dc>
<script type="text/x-dc" data-dc-script data-props='{"$preview":{"width":1200,"height":760}}'>
const PIECES = __PIECES__;
const COUNTRIES = {
  germany: { name: 'Germany', v: { opp: 82, sal: 62, dem: 12, aff: 74 }, salary: '€52–68k', demand: '+12% a year', cost: 'Within budget', skills: [['Python', 1], ['SQL', 1], ['Kubernetes', 0], ['German A2', 0]] },
  canada: { name: 'Canada', v: { opp: 79, sal: 72, dem: 6, aff: 61 }, salary: 'C$78–96k', demand: '+6% a year', cost: 'Slightly over', skills: [['Python', 1], ['SQL', 1], ['React', 1], ['Kubernetes', 0]] },
  usa: { name: 'United States', v: { opp: 76, sal: 105, dem: 3, aff: 38 }, salary: '$95–130k', demand: '+3% a year', cost: 'Over budget', skills: [['Python', 1], ['SQL', 1], ['Kubernetes', 0], ['AWS', 0]] },
  uk: { name: 'United Kingdom', v: { opp: 74, sal: 70, dem: -2, aff: 52 }, salary: '£45–60k', demand: '−2% a year', cost: 'Slightly over', skills: [['Python', 1], ['SQL', 1], ['React', 1], ['AWS', 0]] },
  australia: { name: 'Australia', v: { opp: 76, sal: 75, dem: 8, aff: 57 }, salary: 'A$95–120k', demand: '+8% a year', cost: 'Slightly over', skills: [['Python', 1], ['SQL', 1], ['Kubernetes', 0], ['AWS', 0]] },
  singapore: { name: 'Singapore', v: { opp: 71, sal: 80, dem: 10, aff: 49 }, salary: 'S$72–95k', demand: '+10% a year', cost: 'Over budget', skills: [['Python', 1], ['SQL', 1], ['Kubernetes', 0], ['Go', 0]] },
};
const SKILLS = {
  gap_k8s: { name: 'Kubernetes', text: 'Asked for in about a third of backend job ads in Germany, Canada and Singapore (sample). Roughly six weeks of evenings to get job-ready.' },
  gap_german: { name: 'German A2', text: 'Not required for most tech roles, but it shows up in 1 in 5 German job ads (sample) and makes daily life far easier.' },
};
const LAYERS = [['opp', 'OPPORTUNITY'], ['sal', 'SALARY'], ['dem', 'DEMAND'], ['aff', 'AFFORDABLE']];
const RANGE = { opp: [65, 85], sal: [55, 110], dem: [-4, 14], aff: [30, 80] };
const RAMP = ['#5E4630', '#8A5C34', '#B56E38', '#E58C46'];

class Component extends DCLogic {
  constructor(props) {
    super(props);
    this.state = { sel: 'germany', hover: null, layer: 'opp', shortlist: ['germany', 'canada', 'australia'], learned: [] };
  }
  colorFor(key) {
    const [lo, hi] = RANGE[this.state.layer];
    const t = (COUNTRIES[key].v[this.state.layer] - lo) / (hi - lo);
    return RAMP[Math.max(0, Math.min(3, Math.floor(t * 4)))];
  }
  renderVals() {
    const s = this.state;
    const pieces = Object.keys(PIECES).map((key) => {
      const p = PIECES[key];
      const isGap = key.startsWith('gap_');
      const learned = s.learned.includes(key);
      const selected = s.sel === key;
      let fill = '#E8E2D0', opacity = 1, transform = 'translate(0px, 0px)';
      if (isGap) {
        fill = learned ? '#C9C48E' : '#9AA08C';
        transform = learned ? 'translate(0px, 0px)' : 'translate(4px, 5px)';
      } else if (key !== 'india') {
        fill = this.colorFor(key);
      }
      if (selected && !(isGap && !learned)) transform = 'translate(-2px, -6px)';
      else if (s.hover === key && !(isGap && !learned)) transform = 'translate(-1px, -3px)';
      const name = isGap ? 'Missing piece: ' + SKILLS[key].name : key === 'india' ? 'Home: India' : COUNTRIES[key].name;
      return {
        d: p.d, fill, opacity, transform, shadowT: isGap && !learned ? 'translate(0px, 0px)' : 'translate(4px, 5px)',
        pinned: s.shortlist.includes(key), pinX: p.cx + 10, pinY: p.cy - 30,
        label: name, selected: selected ? 'true' : 'false',
        bx: p.cx - 31, by: p.cy - 31,
        pick: () => this.setState({ sel: key }),
        enter: () => this.setState({ hover: key }),
        leave: () => this.setState({ hover: null }),
      };
    });
    const layerName = LAYERS.find((l) => l[0] === s.layer)[1];
    const layers = LAYERS.map(([k, name]) => ({
      name, on: s.layer === k ? 'true' : 'false',
      bg: s.layer === k ? '#1E2419' : 'transparent', fg: s.layer === k ? '#E8E2D0' : '#1E2419',
      pick: () => this.setState({ layer: k }),
    }));
    const isGap = s.sel.startsWith('gap_');
    const isHome = s.sel === 'india';
    let c = { upper: '', big: '', color: '', salary: '', demand: '', cost: '', skills: [], btnText: '', btnBg: '', btnFg: '' };
    if (!isGap && !isHome) {
      const C = COUNTRIES[s.sel];
      const v = C.v[s.layer];
      const short = s.shortlist.includes(s.sel);
      c = {
        upper: C.name.toUpperCase(),
        big: s.layer === 'sal' ? '$' + v + 'k' : s.layer === 'dem' ? (v > 0 ? '+' : '') + v + '%' : String(v),
        color: this.colorFor(s.sel) === RAMP[0] ? '#B56E38' : this.colorFor(s.sel),
        salary: C.salary, demand: C.demand, cost: C.cost,
        skills: C.skills.map(([n, have]) => {
          const found = (n === 'Kubernetes' && s.learned.includes('gap_k8s')) || (n === 'German A2' && s.learned.includes('gap_german'));
          const ok = have || found;
          return { text: (ok ? '✓ ' : '+ ') + n, border: ok ? '#6E7558' : '#C97A3A', color: ok ? '#E8E2D0' : '#E58C46', bg: 'transparent' };
        }),
        btnText: short ? '✓ ON YOUR SHORTLIST' : '+ ADD TO SHORTLIST',
        btnBg: short ? '#C97A3A' : 'transparent', btnFg: short ? '#1E2419' : '#E8E2D0',
      };
    }
    let k = { kicker: '', upper: '', text: '', btnText: '', btnBg: '', btnFg: '' };
    if (isGap) {
      const K = SKILLS[s.sel];
      const done = s.learned.includes(s.sel);
      k = {
        kicker: done ? 'PIECE FOUND' : 'MISSING PIECE · SKILL GAP', upper: K.name.toUpperCase(), text: K.text,
        btnText: done ? '✓ LEARNED · PIECE PLACED' : "I'VE LEARNED THIS",
        btnBg: done ? '#C97A3A' : 'transparent', btnFg: done ? '#1E2419' : '#E8E2D0',
      };
    }
    const found = s.learned.length;
    const progress = [];
    for (let i = 0; i < 6; i++) {
      const filled = i < s.shortlist.length + found;
      progress.push({ bg: filled ? (i < s.shortlist.length ? '#C97A3A' : '#C9C48E') : 'transparent' });
    }
    const sel = s.sel;
    const gerT = sel === 'germany' ? 'translate(-2px, -6px)' : s.hover === 'germany' ? 'translate(-1px, -3px)' : 'translate(0px, 0px)';
    return {
      pieces, layers, c, k,
      isCountry: !isGap && !isHome, isSkill: isGap, isHome,
      layerUpper: layerName,
      archTransform: gerT, archStep: this.colorFor('germany'),
      shortCount: String(s.shortlist.length),
      foundText: found + ' of 2',
      progress,
      hint: found === 2 ? 'Puzzle complete. Time to plan the timeline.' : 'Tip: click a sage hole on the map to find a missing piece.',
      toggleShortlist: () => {
        if (isGap || isHome) return;
        const has = s.shortlist.includes(sel);
        this.setState({ shortlist: has ? s.shortlist.filter((x) => x !== sel) : s.shortlist.concat([sel]) });
      },
      learn: () => {
        if (!isGap || s.learned.includes(sel)) return;
        this.setState({ learned: s.learned.concat([sel]) });
      },
    };
  }
}
</script>
</body>
</html>
'''

html = (HTML.replace("__LABELS__", labels)
        .replace("__PIECES__", json.dumps({k: {"d": v["d"], "cx": v["cx"], "cy": v["cy"]} for k, v in P.items()}))
        .replace("__GX__", str(g["cx"] - 11)).replace("__GY__", str(g["cy"] - 16)))
open(OUT, "w").write(html)
print(len(html))
