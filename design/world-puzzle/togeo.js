const topo = require('topojson-client');
const land = require('world-atlas/land-50m.json');
const countries = require('world-atlas/countries-110m.json');
const fs = require('fs');
fs.writeFileSync('land.geojson', JSON.stringify(topo.feature(land, land.objects.land)));
fs.writeFileSync('borders.geojson', JSON.stringify(topo.mesh(countries, countries.objects.countries, (a, b) => a !== b)));
console.log('ok');
