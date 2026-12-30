(() => {
  'use strict';

  const length = 12000, step = 25, width = 10;
  const bands = [[3, 21], [5, -14], [8, 6], [13, 6], [17, -3], [27, 2], [41, -0.7]];
  const assumptions = [
    'Synthetic 12 km corridor. Base elevation is 100 + 40x / 12000 metres at distance x in metres. Samples every 25 m.',
    'Ground adds (relief % / 100) × Σ A sin(kx), k = nπ / 12000 per m. [n, A in m] = ' + JSON.stringify(bands) + '.',
    'Track scales each amplitude by exp(−(k × smoothing in m)² / 2). Endpoints stay fixed.',
    'Grade is 100 × dz/dx. Vertical acceleration is (speed in m/s)² × d²z/dx² at constant horizontal speed.',
    'Peaks use absolute sampled values. Cut and fill use trapezoidal integration over a 10 m wide strip.',
    'Illustrative only. Excludes suspension, transitions, side slopes, structures and material changes.'
  ];

  function simulate({ speed, smoothing, relief }) {
    const waves = bands.map(([n, amplitude]) => {
      const k = n * Math.PI / length;
      const ground = amplitude * relief / 100;
      return { k, ground, track: ground * Math.exp(-0.5 * (smoothing * k) ** 2) };
    });
    const samples = [];
    let cut = 0, fill = 0, peakGrade = 0, peakAcceleration = 0;
    for (let x = 0; x <= length; x += step) {
      let ground = 100 + 40 * x / length, track = ground;
      let slope = 40 / length, second = 0;
      for (const wave of waves) {
        const phase = wave.k * x;
        const sine = Math.sin(phase);
        ground += wave.ground * sine;
        track += wave.track * sine;
        slope += wave.track * wave.k * Math.cos(phase);
        second -= wave.track * wave.k ** 2 * sine;
      }
      const acceleration = (speed / 3.6) ** 2 * second;
      const grade = 100 * slope;
      peakGrade = Math.max(peakGrade, Math.abs(grade));
      peakAcceleration = Math.max(peakAcceleration, Math.abs(acceleration));
      const area = width * step * (x === 0 || x === length ? 0.5 : 1);
      cut += Math.max(ground - track, 0) * area;
      fill += Math.max(track - ground, 0) * area;
      samples.push({ x, ground, track, grade, acceleration });
    }
    return { speed, smoothing, relief, samples, cut, fill, earthwork: cut + fill, peakGrade, peakAcceleration };
  }

  const inputs = [['speed', 'km/h'], ['smoothing', 'm'], ['relief', '%']];
  const outputs = [['peakGrade', '%'], ['peakAcceleration', 'm/s²'], ['cut', 'm³'], ['fill', 'm³'], ['earthwork', 'm³']];

  function payload(current, baseline) {
    function record(label, run) {
      const quantity = ([name, unit]) => ({ name, value: +run[name].toFixed(6), unit });
      return { label, inputs: inputs.map(quantity), outputs: outputs.map(quantity) };
    }
    return {
      artifact_type: 'scenario-model', schema_version: '1.0.0', model_id: 'harmonic-rail-v1',
      assumptions, scenarios: [record('Current', current), record('Baseline', baseline)]
    };
  }

  function csv(current, baseline) {
    const rows = ['scenario,speed_km_h,smoothing_m,relief_pct,distance_m,ground_m,track_m,grade_pct,vertical_acceleration_m_s2'];
    for (const [label, run] of [['Current', current], ['Baseline', baseline]]) {
      for (const { x, ground, track, grade, acceleration } of run.samples) {
        rows.push([label, run.speed, run.smoothing, run.relief, x, ground.toFixed(6), track.toFixed(6),
          grade.toFixed(6), acceleration.toFixed(6)].join(','));
      }
    }
    return rows.join('\r\n') + '\r\n';
  }

  function formatPercentDelta(currentVal, baselineVal) {
    if (!Number.isFinite(baselineVal) || baselineVal === 0 || !Number.isFinite(currentVal)) return '';
    const pct = ((currentVal - baselineVal) / Math.abs(baselineVal)) * 100;
    const rounded = Math.round(Math.abs(pct) * 10) / 10;
    if (rounded === 0) return '';
    const label = Number.isInteger(rounded) ? String(rounded) : rounded.toFixed(1);
    return `${pct > 0 ? '+' : '−'}${label}%`;
  }

  function summarizeComparison(current, baseline) {
    const pct = (a, b) => {
      const formatted = formatPercentDelta(a, b);
      return formatted ? ` (${formatted})` : '';
    };
    return [
      'Rail–Terrain Studio comparison (harmonic-rail-v1)',
      `Current:  ${current.speed} km/h · ${current.smoothing} m smoothing · ${current.relief}% relief`,
      `Baseline: ${baseline.speed} km/h · ${baseline.smoothing} m smoothing · ${baseline.relief}% relief`,
      `Peak vertical acceleration: ${current.peakAcceleration.toFixed(3)} m/s² vs ${baseline.peakAcceleration.toFixed(3)} m/s²${pct(current.peakAcceleration, baseline.peakAcceleration)}`,
      `Steepest grade: ${current.peakGrade.toFixed(2)}% vs ${baseline.peakGrade.toFixed(2)}%${pct(current.peakGrade, baseline.peakGrade)}`,
      `Cut + fill: ${Math.round(current.earthwork).toLocaleString('en-US')} m³ vs ${Math.round(baseline.earthwork).toLocaleString('en-US')} m³${pct(current.earthwork, baseline.earthwork)}`,
    ].join('\n');
  }

  if (typeof document === 'undefined') {
    module.exports = { simulate, payload, csv, formatPercentDelta, summarizeComparison };
    return;
  }

  const root = document.getElementById('terrain');
  const find = id => document.getElementById('rail-' + id);
  const initial = { speed: 240, smoothing: 500, relief: 100 };
  const settings = [
    ['speed', 'Train speed', 60, 360, 10, 'km/h'],
    ['smoothing', 'Track smoothing', 0, 1400, 25, 'm'],
    ['relief', 'Terrain relief', 0, 160, 5, '%']
  ];
  const metrics = [
    ['peakAcceleration', 'Peak vertical acceleration', 'm/s²', 3],
    ['peakGrade', 'Steepest grade', '%', 2],
    ['earthwork', 'Cut + fill', 'm³', 0]
  ];
  root.innerHTML = `
    <section class="panel rail-board" aria-label="Railway simulation">
      <div class="rail-plot">
        <div class="row rail-title">
          <div class="rail-mode" role="group" aria-label="Profile chart">
            <button id="rail-elevation" type="button" aria-pressed="true">Elevation</button>
            <button id="rail-acceleration" type="button" aria-pressed="false">Vertical acceleration</button>
          </div>
          <div class="rail-legend"><span id="rail-reference"></span><span id="rail-series"></span></div>
        </div>
        <div id="rail-chart" role="slider" aria-label="Inspect the route by distance in metres"
             aria-valuemin="0" aria-valuemax="${length}" tabindex="0"></div>
        <div class="rail-inspection mono">
          <button type="button" id="rail-play" aria-label="Play route preview" title="Play route preview"></button>
          <span id="rail-station"></span>
          <span id="rail-height"></span>
          <span id="rail-depth"></span>
        </div>
      </div>
      <section class="rail-controls" aria-labelledby="rail-inputs">
        <div class="row rail-title">
          <h2 id="rail-inputs">Parameters</h2>
          <button type="button" id="rail-reset" class="quiet">Reset</button>
        </div>
        ${settings.map(([key, name, min, max, increment, unit]) => `
          <div class="rail-control">
            <div class="rail-label">
              <label for="rail-${key}">${name}</label>
              <output for="rail-${key}" id="rail-${key}-value"></output>
            </div>
            <input id="rail-${key}" type="range" min="${min}" max="${max}" step="${increment}" value="${initial[key]}">
            <div class="muted mono"><span>${min} ${unit}</span><span>${max} ${unit}</span></div>
          </div>`).join('')}
      </section>
      <div id="rail-metrics" aria-live="polite" aria-atomic="true"></div>
    </section>

    <section class="rail-comparison" aria-label="Scenario comparison">
      <div class="row">
        <strong>Baseline</strong>
        <span id="rail-baseline" class="mono muted"></span>
        <button type="button" id="rail-pin">Set current as baseline</button>
      </div>
      <div class="actions">
        <button type="button" id="rail-copy">Copy summary</button>
        <button type="button" id="rail-csv">Download CSV</button>
        <button type="button" id="rail-json" class="primary">Export JSON</button>
      </div>
    </section>

    <details class="panel">
      <summary>Comparison table and model assumptions</summary>
      <table>
        <caption class="sr-only">Comparison of current and baseline railway model parameters and outputs</caption>
        <thead><tr><th scope="col">Measure</th><th scope="col">Current</th><th scope="col">Baseline</th></tr></thead>
        <tbody id="rail-table"></tbody>
      </table>
      <ul class="muted">${assumptions.map(line => `<li>${line}</li>`).join('')}</ul>
      <p class="muted">The chart exaggerates elevation and rescales acceleration to fit both runs. The marker advances at 12 times the selected speed. Grade changes use percentage points (pp). CSV includes all 481 stations for each run. JSON compares summary measures.</p>
    </details>`;

  const chart = find('chart');
  let current, baseline;
  let station = 7000, frame = null;
  const top = 10;
  let acceleration = false, min, max, left, plotWidth, plotHeight;
  const X = x => left + x * plotWidth / length;
  const Y = z => top + (max - z) * plotHeight / (max - min);

  function draw() {
    const w = chart.clientWidth, h = chart.clientHeight;
    if (w < 80 || h < 80) return;
    const peak = Math.max(current.peakAcceleration, baseline.peakAcceleration);
    const limit = [0.25, 0.5, 1, 2, 3, 4, 5].find(n => n >= peak) || Math.ceil(peak);
    min = acceleration ? -limit : 50;
    max = acceleration ? limit : 200;
    left = acceleration ? 76 : 42;
    plotWidth = w - left - 12;
    plotHeight = h - top - 30;
    const bottom = Y(min);
    find('reference').textContent = acceleration ? 'Baseline' : 'Ground';
    find('series').textContent = acceleration ? 'Current' : 'Track';
    let grid = '';
    for (let z = min; z <= max; z += acceleration ? limit / 2 : w > 430 ? 25 : 50) {
      grid += `<path d="M${left} ${Y(z)}H${X(length)}"/>
               <text x="${left - 8}" y="${Y(z) + 4}" text-anchor="end">${z} ${acceleration ? 'm/s²' : 'm'}</text>`;
    }
    for (let x = 0; x <= length; x += plotWidth > 390 ? 2000 : plotWidth > 230 ? 3000 : 4000) {
      grid += `<path d="M${X(x)} ${top}V${bottom}"/>
               <text x="${X(x)}" y="${bottom + 20}" text-anchor="${x === length ? 'end' : 'middle'}">${x/1000} km</text>`;
    }
    const line = (run, field) => 'M' + run.samples.map(p => `${X(p.x).toFixed(2)},${Y(p[field]).toFixed(2)}`).join(' ');
    const reference = acceleration ? line(baseline, 'acceleration') : line(current, 'ground');
    const series = line(current, acceleration ? 'acceleration' : 'track');
    const datum = acceleration ? Y(0) : bottom;
    chart.innerHTML = `
      <svg aria-hidden="true" width="100%" height="100%" viewBox="0 0 ${w} ${h}">
        <defs>
          <linearGradient id="rail-shade" x2="0" y2="1">
            <stop stop-color="var(--accent)" stop-opacity=".38"/>
            <stop offset="1" stop-color="var(--accent)" stop-opacity=".025"/>
          </linearGradient>
          <pattern id="rail-dots" patternUnits="userSpaceOnUse" width="5" height="5">
            <circle cx="1" cy="1" r=".65" fill="var(--accent)" opacity=".36"/>
          </pattern>
          <path id="rail-mass" d="${reference}V${datum}H${left}Z"/>
        </defs>
        <g class="rail-grid">${grid}</g>
        <use href="#rail-mass" fill="url(#rail-shade)"/>
        <use href="#rail-mass" fill="url(#rail-dots)"/>
        <g fill="none" stroke-linejoin="round">
          <path d="${reference}" stroke="var(--accent)" stroke-width="2"/>
          <path d="${series}" stroke="#12161b" stroke-opacity=".8" stroke-width="5"/>
          <path d="${series}" stroke="var(--amber)" stroke-width="2.6"/>
        </g>
        <g id="rail-marker">
          <path d="M0 ${top}V${bottom}" stroke="currentColor" stroke-dasharray="3 3" opacity=".75"/>
          <circle id="rail-ground" r="3" fill="var(--accent)" stroke="var(--panel)"/>
          <circle id="rail-track" r="5.5" stroke-width="2" stroke="var(--amber)" fill="var(--panel)"/>
        </g>
      </svg>`;
    inspect(station);
  }

  function inspect(metres) {
    if (!Number.isFinite(metres)) return;
    const marker = find('marker');
    const groundDot = find('ground');
    const trackDot = find('track');
    if (!marker || !groundDot || !trackDot) return;
    station = Math.min(length, Math.max(0, Math.round(metres / step) * step));
    const { ground, track, acceleration: a } = current.samples[station / step];
    const b = baseline.samples[station / step].acceleration;
    marker.setAttribute('transform', 'translate(' + X(station) + ' 0)');
    groundDot.setAttribute('cy', Y(acceleration ? b : ground));
    trackDot.setAttribute('cy', Y(acceleration ? a : track));
    const offset = track - ground;
    const depth = Math.abs(offset) < 0.05 ? 'At grade' :
      (offset > 0 ? 'Fill ' : 'Cut ') + Math.abs(offset).toFixed(1) + ' m';
    const km = (station / 1000).toFixed(3) + ' km';
    find('station').textContent = km;
    find('height').textContent = acceleration ? a.toFixed(3) + ' m/s²' : 'Track ' + track.toFixed(1) + ' m';
    find('depth').textContent = acceleration ? b.toFixed(3) + ' m/s²' : depth;
    chart.setAttribute('aria-valuenow', station);
    chart.setAttribute('aria-valuetext', acceleration
      ? `${km}, current ${a.toFixed(3)} m/s², baseline ${b.toFixed(3)} m/s²`
      : `${km}, ground ${ground.toFixed(1)} m, track ${track.toFixed(1)} m, ${depth}`);
  }

  let stepTimer = null;
  function setPlayback(playing) {
    const button = find('play');
    button.title = playing ? 'Pause route preview' : 'Play route preview';
    button.setAttribute('aria-label', button.title);
    button.innerHTML = `<svg width="15" height="15" viewBox="0 0 16 16" aria-hidden="true">
      <path fill="currentColor" d="${playing ? 'M3 2h4v12H3z M9 2h4v12H9z' : 'M3 1L15 8L3 15Z'}"/></svg>`;
    if (frame !== null) cancelAnimationFrame(frame);
    if (stepTimer !== null) clearInterval(stepTimer);
    frame = null;
    stepTimer = null;
    if (!playing) return;
    const reduceMotion = typeof window !== 'undefined' && typeof window.matchMedia === 'function'
      && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (reduceMotion) {
      if (station === length) inspect(0);
      stepTimer = setInterval(() => {
        inspect(station + 500);
        if (station === length) setPlayback(false);
      }, 250);
      return;
    }
    const start = performance.now();
    const origin = station === length ? 0 : station;
    // Compress trip time by a factor of 12. The marker follows the speed setting.
    function advance(time) {
      inspect(origin + (time - start) / 1000 * current.speed / 3.6 * 12);
      if (station === length) setPlayback(false);
      else frame = requestAnimationFrame(advance);
    }
    frame = requestAnimationFrame(advance);
  }

  function format(number, digits) {
    return number.toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits });
  }

  function compare() {
    find('metrics').innerHTML = metrics.map(([key, name, unit, digits]) => {
      const delta = current[key] - baseline[key];
      const precision = 10 ** -digits;
      const difference = Math.abs(delta) < 0.5 * precision
        ? '≈0' : (delta > 0 ? '+' : '−') + format(Math.abs(delta), digits);
      const pct = Math.abs(delta) >= 0.5 * precision ? formatPercentDelta(current[key], baseline[key]) : '';
      const change = delta === 0 ? 'Matches baseline' :
        difference + ' ' + (unit === '%' ? 'pp' : unit) + (pct ? ` (${pct})` : '') + ' vs baseline';
      return `<div><span class="muted">${name}</span>
        <strong>${format(current[key], digits)} <small>${unit}</small></strong>
        <span class="mono">${change}</span></div>`;
    }).join('');
    find('baseline').textContent = `${baseline.speed} km/h · ${baseline.smoothing} m smoothing · ${baseline.relief}% relief`;
    const rows = [...settings.map(([key, name, , , , unit]) => [key, name, unit, 0]),
      ...metrics, ['cut', 'Cut', 'm³', 0], ['fill', 'Fill', 'm³', 0]];
    find('table').innerHTML = rows.map(([key, name, unit, digits]) =>
      `<tr><th scope="row">${name} (${unit})</th><td>${format(current[key], digits)}</td><td>${format(baseline[key], digits)}</td></tr>`
    ).join('');
  }

  function update() {
    setPlayback(false);
    const values = {};
    for (const [key, , , , , unit] of settings) {
      const input = find(key);
      values[key] = input.valueAsNumber;
      const label = input.value + ' ' + unit;
      input.setAttribute('aria-valuetext', label);
      find(key + '-value').textContent = label;
    }
    current = simulate(values);
    draw();
    compare();
  }

  function reset() {
    for (const [key] of settings) find(key).value = initial[key];
    baseline = simulate({ ...initial, smoothing: 150 });
    station = 7000;
    acceleration = false;
    find('elevation').setAttribute('aria-pressed', 'true');
    find('acceleration').setAttribute('aria-pressed', 'false');
    update();
  }

  function isPlaying() {
    return frame !== null || stepTimer !== null;
  }

  function point(event) {
    if (!(plotWidth > 0)) return;
    if (isPlaying()) setPlayback(false);
    inspect((event.clientX - chart.getBoundingClientRect().left - left) * length / plotWidth);
  }

  chart.addEventListener('pointerdown', event => {
    if (typeof chart.setPointerCapture === 'function' && event.pointerId !== undefined) {
      try { chart.setPointerCapture(event.pointerId); } catch (_err) { /* ignore synthetic pointer events */ }
    }
    point(event);
  });
  chart.addEventListener('pointermove', event => {
    if (event.buttons || (event.pointerType === 'mouse' && !isPlaying())) point(event);
  });
  chart.addEventListener('keydown', event => {
    const next = {
      Home: 0, End: length, ArrowLeft: station - step, ArrowRight: station + step,
      ArrowUp: station + step, ArrowDown: station - step, PageUp: station + 500, PageDown: station - 500
    };
    if (Object.hasOwn(next, event.key)) {
      event.preventDefault();
      setPlayback(false);
      inspect(next[event.key]);
    }
  });
  find('play').addEventListener('click', () => setPlayback(!isPlaying()));
  for (const mode of ['elevation', 'acceleration']) {
    find(mode).addEventListener('click', () => {
      acceleration = mode === 'acceleration';
      find('elevation').setAttribute('aria-pressed', String(!acceleration));
      find('acceleration').setAttribute('aria-pressed', String(acceleration));
      draw();
    });
  }
  for (const [key] of settings) find(key).addEventListener('input', update);
  find('reset').addEventListener('click', reset);
  find('pin').addEventListener('click', () => { baseline = current; compare(); draw(); });
  find('copy').addEventListener('click', () => {
    if (window.Lab && typeof window.Lab.copyText === 'function') {
      window.Lab.copyText(summarizeComparison(current, baseline), 'Summary');
    }
  });
  find('json').addEventListener('click', () => window.Lab.exportArtifact(payload(current, baseline)));
  find('csv').addEventListener('click', () => window.Lab.download('rail-profile.csv', csv(current, baseline), 'text/csv;charset=utf-8'));
  reset();
  new ResizeObserver(draw).observe(chart);
})();
