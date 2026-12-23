// The controller's own web page. Served by the device at /0.js (web_server:
// js_include). Reads ESPHome's live event stream (/events), posts commands
// back to it, and gets the last 24 hours and the owner's header from
// /fireplace.json (components/fireplace_page). Needs nothing from the internet.
//
// Entity names below must match the firmware. Only "Fireplace" is required:
// controls for anything the build doesn't have stay hidden.
//
// The fireplace has no way to report back, so the page shows what the
// controller last sent.
{
  const LIGHT = 'light/Fireplace', FAN = 'fan/Fan', THERMOSTAT = 'climate/Thermostat',
    ROOM = 'sensor/Room temperature', LEFT = 'sensor/Runtime remaining', LIMIT = 'number/Runtime limit (hours)';
  const DAY = 24 * 3600e3;
  const LOST_AFTER = 35e3;  // the device sends something at least every 10 s
  const FLAME = '<svg viewBox="0 0 24 28" fill="currentColor" aria-hidden="true"><path d="M13.2 0c.9 4.7-1.3 7-3.5 9.5C7.5 12 4 14.6 4 19.2 4 24.2 7.7 28 12.3 28S21 24.4 21 19.4c0-4.1-2.2-7.4-4-9.3-.1 2-.7 3.5-2 4.4C15.6 9.3 15.7 3.6 13.2 0zM12.5 25.5c-2.3 0-4-1.7-4-3.9 0-2.6 2.1-3.7 3.2-6.1 2.4 1.7 4.8 3.7 4.8 6.2 0 2.2-1.7 3.8-4 3.8z"/></svg>';

  const id = (name) => name.toLowerCase().replace(/[^a-z]+/g, '-');
  const $ = (s) => document.getElementById(s);
  const setText = (el, s) => { if (el.textContent !== s) el.textContent = s; };

  // data-needs="entity" hides a row or card the firmware has no entity for.
  const stepper = (name, label, help, unit) => `<div class="row" data-needs="number/${name}"><div><label for="${id(name)}">${label}</label>
    <p class="sub">${help}</p></div><div class="step" data-number="number/${name}" data-label="${label.split(',')[0]}" data-unit="${unit}">
    <button type="button" data-by="-1" aria-label="Lower ${label}">−</button>
    <input id="${id(name)}" type="number" autocomplete="off">
    <button type="button" data-by="1" aria-label="Raise ${label}">+</button></div></div>`;
  const toggle = (name, label, help = '') => `<div class="row" data-needs="switch/${name}"><div><label for="${id(name)}">${label}</label>
    ${help && `<p class="sub">${help}</p>`}</div><input class="switch" id="${id(name)}" data-switch="${name}" type="checkbox" role="switch"></div>`;
  const levels = (key, from) => `<div class="levels" id="${key}" role="group" aria-labelledby="${key}-name">${
    Array.from({ length: 7 - from }, (_, i) => i + from).map((n) => `<button type="button" data-level="${n}" aria-pressed="false">${n || 'Off'}</button>`).join('')}</div>`;

  document.documentElement.lang = 'en';
  if (!document.querySelector('meta[name=viewport]')) {
    const m = document.createElement('meta');
    m.name = 'viewport'; m.content = 'width=device-width, initial-scale=1';
    document.head.append(m);
  }
  document.title = 'Fireplace';
  try {
    const t = localStorage.getItem('theme');
    if (t) document.documentElement.dataset.theme = t;
  } catch (e) {}

  document.querySelector('esp-app').innerHTML = `
  <header class="masthead"><span class="mark" id="mark">${FLAME}</span>
    <span class="wordmark" id="wordmark" hidden></span><span class="product alone" id="product">Fireplace</span>
    <button class="theme" id="theme" type="button" aria-label="Switch between light and dark"><svg viewBox="0 0 20 20" width="20" height="20" aria-hidden="true"><circle cx="10" cy="10" r="8" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M10 2a8 8 0 0 1 0 16z" fill="currentColor"/></svg></button></header>
  <main>
    <h1 id="headline" role="status">Connecting</h1>
    <p class="lede" id="lede">Waiting for the controller to answer.</p>
    <div class="pair" id="now">
      <section class="card" aria-label="Fire">
        <div class="card-head"><h3>Fire</h3><span class="chip" id="fire-chip">Waiting</span></div>
        <p class="big none" id="fire-big">–</p>
        <p class="sub" id="fire-sub">&nbsp;</p>
        <div class="actions"><button class="btn main" id="on" type="button" disabled>Light the fire</button>
          <button class="btn main off" id="off" type="button">Turn off</button></div>
        <div class="row stack"><span class="name" id="flame-name">Flame</span><p class="sub" id="flame-help">&nbsp;</p>${levels('flame', 1)}</div>
        <div class="row stack" data-needs="${FAN}"><span class="name" id="fan-name">Fan</span>${levels('fan', 0)}</div>
        <div class="row stack" data-needs="light/Fireplace light"><span class="name" id="lamp-name">Light</span>
          <p class="sub">Works only while the fire is lit.</p>${levels('lamp', 0)}</div>
        ${toggle('Secondary burner', 'Secondary burner')}${toggle('Aux', 'Aux')}
      </section>
      <section class="card" aria-label="Room" data-needs="${ROOM}">
        <div class="card-head"><h3>Room</h3><span class="chip" id="room-chip" data-needs="${THERMOSTAT}">Waiting</span></div>
        <p class="big none" id="room-big">–</p>
        <p class="sub" id="room-sub">&nbsp;</p>
        <div class="row" data-needs="${THERMOSTAT}"><div><label for="heat">Thermostat</label>
          <p class="sub" id="heat-help">Lights the fire when the room is too cold.</p></div>
          <input class="switch" id="heat" type="checkbox" role="switch"></div>
        <div class="row" data-needs="${THERMOSTAT}"><div><label for="goal">Set to, °F</label></div>
          <div class="step" data-goal><button type="button" data-by="-1" aria-label="Lower the set temperature">−</button>
          <input id="goal" type="number" step="1" autocomplete="off">
          <button type="button" data-by="1" aria-label="Raise the set temperature">+</button></div></div>
        <figure><figcaption><span id="span">Temperature, °F</span><span id="at"></span></figcaption>
        <svg class="chart" id="chart" role="img"></svg></figure>
      </section>
    </div>
    <h2>Safety</h2>
    <div class="pair">
      <section class="card" data-needs="${LEFT}"><div class="card-head"><h3>Runtime limit</h3><span class="chip" id="left-chip">Waiting</span></div>
        <div class="row"><div><span class="name" id="left">Unknown</span><p class="sub">Starts again whenever someone changes a setting. The thermostat’s own changes don’t count.</p></div>
          <button class="btn" id="extend" type="button">Extend</button></div>
        ${stepper('Runtime limit (hours)', 'Limit, hours', 'The fire turns off after this long.', 'h')}</section>
      <section class="card" data-needs="button/Emergency off"><h3>Emergency off</h3>
        <div class="row"><p class="sub">Sends OFF three times and turns the thermostat off, whatever this page shows. Check that the fire is out.</p></div>
        <button class="btn danger main" id="emergency" type="button" style="width:100%">Emergency off</button></section>
    </div>
    <h2>Settings</h2>
    <div class="pair">
      <section class="card" data-needs="${THERMOSTAT}"><h3>Thermostat</h3>
        ${toggle('Thermostat keeps a low flame', 'Keep a low flame', 'Stays lit at the set temperature. Off: the fire goes out just past it.')}
        ${stepper('Thermostat shutoff margin', 'Turn off above, °F', 'How far past the set temperature the fire goes out.', '°F')}
        ${stepper('Thermostat relight margin', 'Relight below, °F', 'How far under it the fire lights again.', '°F')}
        ${stepper('Thermostat step-down band', 'Step down within, °F', 'The flame gets smaller from here to the set temperature.', '°F')}
        ${stepper('Thermostat fan', 'Fan speed', 'Set once, when the thermostat first lights the fire.', '')}
        ${stepper('Thermostat resend interval', 'Repeat command, minutes', 'Reminds the fireplace after this long without a command. 0 is never.', 'min')}</section>
      <div class="column"><section class="card" data-needs="number/Room temperature offset"><h3>Room sensor</h3>
        ${stepper('Room temperature offset', 'Correction, °F', 'Added to every reading.', '°F')}</section>
      <section class="card" data-needs="switch/Status light"><h3>Status light</h3>
        ${toggle('Status light', 'Light on')}
        <div class="row wrap" data-needs="number/Status light brightness"><label for="dim">Brightness</label><div class="dim">
          <input id="dim" type="range" min="5" max="100" step="5"><output id="dim-out" for="dim"></output></div></div></section>
      <section class="card" data-needs="button/Pair remote"><h3>Original remote</h3>
        <div class="row"><p class="sub" id="pair-help">Pair once so the controller can speak for your remote.</p></div>
        <div class="actions" style="margin-top:0"><button class="btn" id="pair" type="button">Pair remote</button>
          <button class="btn go" id="pair-yes" type="button" hidden>Save pairing</button>
          <button class="btn" id="pair-no" type="button" hidden>Cancel</button></div></section></div>
    </div>
    <h2>Device</h2>
    <dl class="facts"><div><dt>Radio</dt><dd id="radio">Unknown</dd></div><div><dt>Wi-Fi signal</dt><dd id="wifi">Unknown</dd></div>
      <div><dt>Running for</dt><dd id="uptime">Unknown</dd></div><div><dt>Last restart</dt><dd id="reason">Unknown</dd></div>
      <div><dt>Last automatic off</dt><dd id="auto">None since restart</dd></div></dl>
    <div class="actions"><button class="btn" id="restart" type="button">Restart the controller</button></div>
  </main><div class="toast" id="toast" role="alert" hidden></div>`;

  // ---- State from the device ----
  const ent = {};                 // "light/Fireplace" -> merged JSON
  let hist = [], live = [];       // [time, °F or null, flame 0-6], oldest first
  let lastSeen = 0, uptime = null, source = null, opened = 0, title = 'Fireplace';
  const get = (key) => ent[key] || {};
  const has = (key) => key in ent;
  const num = (key) => { const v = parseFloat(get(key).value); return isNaN(v) ? null : v; };
  const toF = (c) => c * 9 / 5 + 32, toC = (f) => (f - 32) * 5 / 9;
  const roomF = (v) => get(ROOM).uom === '°F' ? v : toF(v);
  const room = () => { const v = num(ROOM); return v === null ? null : roomF(v); };
  const isLost = () => Date.now() - lastSeen > LOST_AFTER;
  const lit = () => get(LIGHT).state === 'ON';
  const level = (key) => Math.min(6, Math.max(1, Math.round((get(key).brightness || 255) / 255 * 6)));
  const heat = () => get(THERMOSTAT).mode === 'HEAT';
  const goal = () => { const v = parseFloat(get(THERMOSTAT).target_temperature); return isNaN(v) ? null : Math.round(toF(v)); };
  const flameNow = () => lit() ? level(LIGHT) : 0;

  const deg = (v, digits = 1) => (+v.toFixed(digits) + 0).toFixed(digits).replace('-', '−');
  const clock = (t) => new Date(t).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
  const ago = (s) => s < 3600 ? `${Math.max(1, Math.round(s / 60))} min`
    : s < 86400 ? `${Math.floor(s / 3600)} h ${Math.floor(s % 3600 / 60)} min`
    : `${Math.floor(s / 86400)} d ${Math.floor(s % 86400 / 3600)} h`;

  function onState(e) {
    lastSeen = Date.now();
    let d;
    try { d = JSON.parse(e.data); } catch (err) { return; }
    // Firmware built with an older ESPHome names it name_id.
    const key = d.name_id || d.id;
    if (!key) return;
    ent[key] = Object.assign(ent[key] || {}, d);
    if (key === ROOM || (key === LIGHT && live.length)) {
      live.push([lastSeen, room(), flameNow()]);
      if (live.length > 9000) live.shift();
    }
    render();
  }

  // A reverse proxy with its own login answers with a redirect to its sign-in
  // page once that login has run out. The controller itself never redirects.
  // The open event stream hides this: the page looks live, but no command,
  // OFF included, gets through. Reloading brings the sign-in page up.
  let signedOut = false;
  function askSignIn() {
    if (signedOut) return;
    signedOut = true;
    render();
    setTimeout(() => location.reload(), 4000);
  }
  const redirected = (r) => r.type === 'opaqueredirect';

  async function loadHistory() {
    try {
      const r = await fetch('/fireplace.json', { redirect: 'manual' });
      if (redirected(r)) return askSignIn();
      if (!r.ok) return;
      const d = await r.json(), end = Date.now() - d.age * 1000, n = d.temperature.length;
      // Keep the numbers as sent: the sensor's unit may not be known yet.
      hist = d.temperature.map((v, i) => [end - (n - 1 - i) * d.step * 1000, v === null ? null : v / 100, +d.flame[i]]);
      live = live.filter((p) => p[0] > end);
      if (d.brand) {
        $('wordmark').textContent = d.brand.name;
        if (d.brand.tagline) $('wordmark').append(Object.assign(document.createElement('small'), { textContent: d.brand.tagline }));
        if (d.brand.logo) $('mark').innerHTML = d.brand.logo;  // from the owner's own build
        $('wordmark').hidden = false; $('product').classList.remove('alone');
      }
      render();
    } catch (e) {}
  }

  function connect() {
    if (source) source.close();
    opened = Date.now();
    source = new EventSource('/events');
    source.addEventListener('state', onState);
    source.addEventListener('ping', (e) => {
      lastSeen = Date.now();
      try {
        const d = JSON.parse(e.data);
        if (d.uptime != null) uptime = d.uptime;
        if (d.title) title = d.title;
      } catch (err) {}
      render();
    });
    loadHistory();
  }

  // ---- Commands ----
  const pending = {};             // key -> time until which our own value wins
  const free = (key) => !(pending[key] > Date.now());
  let toastTimer;
  function toast(s) {
    $('toast').textContent = s; $('toast').hidden = false;
    clearTimeout(toastTimer); toastTimer = setTimeout(() => { $('toast').hidden = true; }, 6000);
  }
  // Resolves to true once the controller has accepted the command.
  async function post(key, action, done) {
    pending[key] = Date.now() + 4000;
    const url = '/' + key.split('/').map(encodeURIComponent).join('/') + '/' + action;
    const stop = new AbortController(), timer = setTimeout(() => stop.abort(), 8000);
    let ok = false;
    try {
      const r = await fetch(url, { method: 'POST', body: new URLSearchParams(), signal: stop.signal, redirect: 'manual' });
      if (redirected(r)) askSignIn();
      if (!r.ok) throw new Error(r.status);
      ok = true;
      if (done) toast(done);
    } catch (e) {
      delete pending[key];
      toast(signedOut ? 'Not sent: your sign-in ran out.' : 'That didn’t reach the controller. Try again.');
    }
    clearTimeout(timer);
    render();
    return ok;
  }

  // The flame picker sets the flame when lit; when out it only chooses the
  // flame that "Light the fire" will use, so a stray tap can't light it.
  let wanted = null;
  const light = (n) => post(LIGHT, 'turn_on?brightness=' + Math.round(n * 255 / 6));
  $('on').addEventListener('click', () => { const n = wanted || level(LIGHT); wanted = null; light(n); });

  // Off always goes out, whatever the page believes. The thermostat has to
  // stop too: with the fire out at its set temperature it would relight.
  const FAILED = 'OFF didn’t reach the controller. Use the original remote if the fire is still lit.';
  const SIGNED_OUT = 'OFF was not sent: your sign-in ran out. Sign in and press it again, or use the original remote.';
  let offCheck;
  async function off(press) {
    const jobs = [press()];
    if (has(THERMOSTAT)) jobs.push(post(THERMOSTAT, 'set?mode=OFF'));
    clearTimeout(offCheck);
    if ((await Promise.all(jobs)).includes(false)) return toast(signedOut ? SIGNED_OUT : FAILED);
    toast('OFF sent. Check that the fire is out.');
    offCheck = setTimeout(() => { if (lit() || heat()) toast('The controller still shows the fire or thermostat on. Try Emergency off.'); }, 5000);
  }
  $('off').addEventListener('click', () => off(() => post(LIGHT, 'turn_off')));
  $('emergency').addEventListener('click', () => off(() => post('button/Emergency off', 'press')));
  $('extend').addEventListener('click', () => post('button/Extend runtime', 'press', 'The runtime limit starts again from now.'));

  $('flame').addEventListener('click', (e) => {
    const n = +e.target.dataset.level;
    if (!n) return;
    if (lit()) light(n); else { wanted = n; render(); }
  });
  $('fan').addEventListener('click', (e) => {
    if (!e.target.dataset.level) return;
    const n = +e.target.dataset.level;
    post(FAN, n ? 'turn_on?speed_level=' + n : 'turn_off');
  });
  $('lamp').addEventListener('click', (e) => {
    if (!e.target.dataset.level) return;
    const n = +e.target.dataset.level;
    post('light/Fireplace light', n ? 'turn_on?brightness=' + Math.round(n * 255 / 6) : 'turn_off');
  });
  $('heat').addEventListener('change', (e) => {
    if (!e.target.checked) return off(() => post(LIGHT, 'turn_off'));
    post(THERMOSTAT, 'set?mode=HEAT');
  });
  for (const el of document.querySelectorAll('[data-switch]'))
    el.addEventListener('change', () => post('switch/' + el.dataset.switch, el.checked ? 'turn_on' : 'turn_off'));

  // Number boxes with − and +. Several taps make one save.
  function box(el, key, range, value, save) {
    const input = el.querySelector('input');
    let timer;
    const fit = (v) => {
      const { min, max, step } = range(), places = (String(step).split('.')[1] || '').length;
      return (+(Math.round(Math.min(max, Math.max(min, v)) / step) * step).toFixed(places) + 0).toFixed(places);
    };
    const send = () => {
      clearTimeout(timer);
      const v = parseFloat(input.value);
      if (!range() || isNaN(v)) { delete pending[key]; input.blur(); return render(); }
      input.value = fit(v);
      if (+input.value === value()) { delete pending[key]; return; }
      save(input.value);
    };
    input.addEventListener('change', send);
    input.addEventListener('keydown', (e) => { if (e.key === 'Enter') input.blur(); });
    el.addEventListener('click', (e) => {
      if (!e.target.dataset.by || !range()) return;
      input.value = fit((parseFloat(input.value) || 0) + e.target.dataset.by * range().step);
      pending[key] = Date.now() + 4000;
      clearTimeout(timer); timer = setTimeout(send, 700);
    });
  }
  const goalRange = () => {
    const d = get(THERMOSTAT);
    return d.min_temp === undefined ? null : { min: Math.ceil(toF(+d.min_temp) - 0.01), max: Math.floor(toF(+d.max_temp) + 0.01), step: 1 };
  };
  const GOAL = THERMOSTAT + ' goal';
  box(document.querySelector('[data-goal]'), GOAL, goalRange, goal, async (v) => {
    pending[GOAL] = Date.now() + 4000;
    if (!await post(THERMOSTAT, 'set?target_temperature=' + toC(+v).toFixed(2), `Set to ${v} °F`)) { delete pending[GOAL]; render(); }
  });
  for (const el of document.querySelectorAll('[data-number]')) {
    const key = el.dataset.number, { label, unit } = el.dataset;
    box(el, key, () => { const d = get(key); return d.step === undefined ? null : { min: +d.min_value, max: +d.max_value, step: +d.step }; },
      () => num(key), (v) => post(key, 'set?value=' + v, `${label}: ${v.replace('-', '−')} ${unit}`.trim()));
  }
  const DIM = 'number/Status light brightness';
  $('dim').addEventListener('input', (e) => { pending[DIM] = Date.now() + 4000; setText($('dim-out'), e.target.value + '%'); });
  $('dim').addEventListener('change', (e) => post(DIM, 'set?value=' + e.target.value));

  // Pairing listens for 60 seconds, then stops by itself.
  let pairing;
  function pairMode(on, help) {
    clearTimeout(pairing);
    $('pair').hidden = on; $('pair-yes').hidden = $('pair-no').hidden = !on;
    setText($('pair-help'), help);
    if (on) pairing = setTimeout(() => pairMode(false, 'Stopped listening. Pair again if you didn’t save.'), 65e3);
  }
  $('pair').addEventListener('click', async () => {
    if (await post('button/Pair remote', 'press')) pairMode(true, 'Listening for a minute. Press several different buttons on the original remote, then save.');
  });
  $('pair-yes').addEventListener('click', async () => {
    if (await post('button/Confirm pairing', 'press')) pairMode(false, 'Sent. Now test Turn off, then Light the fire. If nothing happens, pair again and press more buttons.');
  });
  $('pair-no').addEventListener('click', async () => {
    if (await post('button/Cancel pairing', 'press')) pairMode(false, 'Cancelled. The earlier pairing still applies.');
  });

  let sure;
  const calm = () => { clearTimeout(sure); sure = 0; $('restart').classList.remove('sure'); setText($('restart'), 'Restart the controller'); };
  $('restart').addEventListener('click', () => {
    if (sure) { calm(); return post('button/Restart', 'press', 'Restarting. This takes about 10 seconds.'); }
    $('restart').classList.add('sure');
    setText($('restart'), lit() || heat() ? 'Tap again. This turns the fire and thermostat off' : 'Tap again to restart');
    sure = setTimeout(calm, 5000);
  });
  $('theme').addEventListener('click', () => {
    const root = document.documentElement;
    const dark = root.dataset.theme ? root.dataset.theme === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
    root.dataset.theme = dark ? 'light' : 'dark';
    try { localStorage.setItem('theme', root.dataset.theme); } catch (e) {}
  });

  // ---- Drawing ----
  function headline() {
    if (signedOut) return ['Sign in again', 'Your sign-in ran out, so commands don’t reach the controller. Opening the sign-in page.'];
    if (!lastSeen) return Date.now() - opened > 10e3 ? ['Can’t reach the controller', 'Check that it has power and Wi-Fi. Use the original remote until it’s back.']
      : ['Connecting', 'Waiting for the controller to answer.'];
    if (isLost()) return ['Can’t reach the controller', `Last heard at ${clock(lastSeen)}. The fire may have changed since. Use the original remote until it’s back.`];
    if (get('binary_sensor/Radio problem').value === true)
      return ['The radio isn’t working', 'Commands may not reach the fireplace. Use the original remote.'];
    if (!has(LIGHT)) return ['Connecting', 'Waiting for the controller to answer.'];
    const left = num(LEFT), g = goal();
    if (lit() && left !== null && left > 0 && left <= 15)
      return [`The fire turns off in ${ago(left * 60)}`, 'The runtime limit is nearly up. Extend it below to keep the fire going.'];
    const relight = num('number/Thermostat relight margin');
    if (lit()) return ['The fire is lit', heat() && g !== null ? `The thermostat is ${room() !== null && room() >= g ? 'holding the room at' : 'heating the room to'} ${g} °F.` : 'Lit by hand. It stays at this flame until someone changes it.'];
    if (heat() && has(ROOM) && room() === null) return ['The room sensor isn’t answering', 'The thermostat can’t light the fire without it. Check its cable.'];
    if (heat() && g !== null) return ['The fire is out', relight === null ? 'The thermostat will light it when the room cools.'
      : `The thermostat lights it when the room falls to about ${deg(g - relight, relight % 1 ? 1 : 0)} °F.`];
    return ['The fire is out', has(THERMOSTAT) ? 'The thermostat is off, so it stays out until someone lights it.' : 'It stays out until someone lights it.'];
  }

  let chart = null, pointer;
  function draw() {
    const svg = $('chart'), W = svg.clientWidth, H = 210, L = 34, R = 8, T = 16, B = 24, LANE = 30;
    const t1 = Date.now(), from = t1 - DAY, start = live.length ? live[0][0] : t1;
    const data = [...hist.filter((d) => d[0] < start).map(([t, v, f]) => [t, v === null ? null : roomF(v), f]), ...live].filter((d) => d[0] >= from);
    const good = data.filter((d) => d[1] !== null), g = heat() ? goal() : null;
    chart = null;
    if (!W || !good.length) { svg.innerHTML = ''; setText($('span'), 'No readings yet'); return; }
    const t0 = Math.min(data[0][0], t1 - 3600e3), base = H - B - LANE - 10;
    const vals = good.map((d) => d[1]).concat(g === null ? [] : [g]);
    const lo = Math.min(...vals), hi = Math.max(...vals), pad = Math.max(0.5, (hi - lo) * 0.12);
    const step = [1, 2, 5, 10, 20].find((s) => (hi - lo + 2 * pad) / s <= 4) || 50;
    const y0 = Math.floor((lo - pad) / step) * step, y1 = Math.ceil((hi + pad) / step) * step;
    const x = (t) => L + (t - t0) / (t1 - t0) * (W - L - R), y = (v) => T + (y1 - v) / (y1 - y0) * (base - T);
    let s = '';
    for (let v = y0; v <= y1; v += step)
      s += `<line class="grid" x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}"/><text x="${L - 7}" y="${y(v) + 4}" text-anchor="end">${deg(v, 0)}</text>`;
    const hours = [0.25, 0.5, 1, 2, 3, 6, 12].find((h) => (t1 - t0) / 3600e3 / h <= W / 90) || 12, tick = new Date(t0);
    tick.setHours(0, 0, 0, 0);
    for (let t = +tick; t < t1; t += hours * 3600e3)
      if (x(t) > L + 12 && x(t) < W - 24)
        s += `<text x="${x(t)}" y="${H - 5}" text-anchor="middle">${new Date(t).toLocaleTimeString([], hours < 1 ? { hour: 'numeric', minute: '2-digit' } : { hour: 'numeric' })}</text>`;
    // Flame height, 0 to 6, in its own lane under the temperature. A stored
    // entry covers the 5 minutes before it; a live one lasts until the next.
    const floor = H - B;
    let path = '', pen = false, flames = '';
    data.forEach(([t, v, f], i) => {
      if (v === null) pen = false; else { path += (pen ? 'L' : 'M') + x(t).toFixed(1) + ' ' + y(v).toFixed(1); pen = true; }
      if (!f) return;
      const old = t < start, a = Math.max(L, x(old ? t - 300e3 : t)), b = x(old ? t : i + 1 < data.length ? data[i + 1][0] : t1), h = f / 6 * LANE;
      flames += `M${a.toFixed(1)} ${floor}V${(floor - h).toFixed(1)}H${(b + 0.3).toFixed(1)}V${floor}Z`;
    });
    s += `<path class="flame" d="${flames}"/><line class="grid" x1="${L}" x2="${W - R}" y1="${floor}" y2="${floor}"/>
      <text x="${L - 7}" y="${floor - 1}" text-anchor="end">fire</text><path class="series" d="${path}"/>`;
    if (g !== null) s += `<line class="goal" x1="${L}" x2="${W - R}" y1="${y(g)}" y2="${y(g)}"/>
      <text class="goal-label" x="${L + 4}" y="${y(g) - 5}">set to ${g} °F</text>`;
    svg.innerHTML = s + '<g class="hover"></g>';
    chart = { good, x, y, T, bottom: floor };
    const have = t1 - data[0][0], low = Math.min(...good.map((d) => d[1])), high = Math.max(...good.map((d) => d[1]));
    const span = have > DAY - 900e3 ? 'Last 24 hours' : `Last ${ago(have / 1000)}`;
    setText($('span'), `${span}: ${deg(low)} to ${deg(high)} °F`);
    svg.setAttribute('aria-label', `Room temperature and flame. ${span}: lowest ${deg(low)}, highest ${deg(high)} °F${g === null ? '' : `, set to ${g} °F`}.`);
    point();
  }

  function point() {
    const g = $('chart').querySelector('.hover');
    if (!chart || !g || pointer === undefined) { if (g) g.innerHTML = ''; setText($('at'), ''); return; }
    const near = chart.good.reduce((a, b) => Math.abs(chart.x(b[0]) - pointer) < Math.abs(chart.x(a[0]) - pointer) ? b : a);
    const cx = chart.x(near[0]);
    g.innerHTML = `<line class="cross" x1="${cx}" x2="${cx}" y1="${chart.T}" y2="${chart.bottom}"/><circle class="dot" cx="${cx}" cy="${chart.y(near[1])}" r="5"/>`;
    setText($('at'), `${deg(near[1])} °F, ${near[2] ? 'flame ' + near[2] : 'fire out'} at ${clock(near[0])}`);
  }

  const chip = (el, tone, word) => { el.className = 'chip ' + tone; setText(el, word); };
  const big = (el, html) => { el.className = 'big' + (html === '–' || html === 'Out' ? ' none' : ''); if (el.innerHTML !== html) el.innerHTML = html; };
  const press = (key, n, off) => { for (const b of $(key).children) { b.setAttribute('aria-pressed', +b.dataset.level === n); b.disabled = !!off; } };

  let due = 0;
  function render() { if (!due) due = setTimeout(paint, 50); }
  function paint() {
    due = 0;
    const [h, l] = headline(), known = has(LIGHT), old = !!lastSeen && isLost(), t = room(), g = goal(), limit = num(LIMIT);
    let left = num(LEFT);
    if (left === 0 && lit() && limit) left = limit * 60;  // published twice a minute, so late just after lighting
    setText($('headline'), h); setText($('lede'), l);
    setText($('product'), title);
    document.title = known && !old ? `${lit() ? 'Lit' : 'Out'}${t === null ? '' : ` · ${deg(t, 0)}°`} · ${title}` : title;
    $('now').classList.toggle('lost', old);
    for (const el of document.querySelectorAll('[data-needs]')) el.hidden = !has(el.dataset.needs);

    if (lit()) wanted = null;
    chip($('fire-chip'), old || !known ? '' : lit() ? 'lit' : '', old ? 'Old reading' : !known ? 'Waiting' : lit() ? (heat() ? 'Lit by thermostat' : 'Lit by hand') : heat() ? 'Waiting to light' : 'Out');
    big($('fire-big'), !known ? '–' : lit() ? `${level(LIGHT)}<span class="of">of 6</span>` : 'Out');
    setText($('fire-sub'), !known ? '\u00a0' : `${lit() ? 'Flame height last sent.' : 'Last command sent.'} The fireplace can’t report back.`);
    $('on').disabled = !known || lit() || old;
    $('on').className = 'btn main' + (known && !lit() ? ' go' : '');
    setText($('flame-name'), lit() ? 'Flame' : 'Flame when lit');
    setText($('flame-help'), heat() ? (lit() ? 'Changing it by hand turns the thermostat off.' : 'Lighting by hand turns the thermostat off.') : lit() ? 'Changes right away.' : 'Used by Light the fire.');
    if (free(LIGHT)) press('flame', wanted || (known ? level(LIGHT) : 0), !known || old);
    const fan = get(FAN), lamp = get('light/Fireplace light');
    if (free(FAN)) press('fan', fan.state === 'ON' ? fan.speed_level : 0, old);
    press('lamp', lamp.state === 'ON' ? level('light/Fireplace light') : 0, old || !lit());

    const action = get(THERMOSTAT).action;
    chip($('room-chip'), old || !heat() ? '' : action === 'HEATING' ? 'lit' : 'ok', old ? 'Old reading' : !heat() ? 'Thermostat off' : action === 'HEATING' ? 'Heating' : 'Warm enough');
    big($('room-big'), t === null ? '–' : `${deg(t)}<span>°F</span>`);
    const damp = num('sensor/Room humidity');
    setText($('room-sub'), t === null && has(ROOM) ? 'No reading' : damp === null ? '\u00a0' : `${Math.round(damp)}% humidity`);
    if (free(THERMOSTAT)) $('heat').checked = heat();
    setText($('heat-help'), heat() ? 'Turning it off also turns the fire off.' : 'Lights the fire when the room is too cold.');
    if (goalRange()) { $('goal').min = goalRange().min; $('goal').max = goalRange().max; }
    if (free(GOAL) && document.activeElement !== $('goal') && g !== null) $('goal').value = g;
    if (has(ROOM)) draw();

    const running = left !== null && left > 0;
    chip($('left-chip'), running && left <= 15 ? 'warn' : '', running ? 'Counting down' : left === null && known ? 'No limit' : 'Not running');
    setText($('left'), running ? `Turns off in ${ago(left * 60)}` : left === null && known ? 'Nothing turns the fire off by itself' : 'Starts when the fire is lit');
    $('extend').disabled = !running || old;

    for (const el of document.querySelectorAll('[data-number]')) {
      const key = el.dataset.number, d = get(key), input = el.querySelector('input');
      if (d.step === undefined) continue;
      input.min = d.min_value; input.max = d.max_value; input.step = d.step;
      if (free(key) && document.activeElement !== input && !isNaN(parseFloat(d.value))) input.value = d.value;
    }
    for (const el of document.querySelectorAll('[data-switch]'))
      if (free('switch/' + el.dataset.switch)) el.checked = get('switch/' + el.dataset.switch).value === true;
    const dim = num(DIM);
    if (dim !== null && free(DIM)) { $('dim').value = dim; setText($('dim-out'), dim + '%'); }

    const fault = get('binary_sensor/Radio problem').value, db = num('sensor/Wi-Fi signal');
    setText($('radio'), fault === undefined ? 'Unknown' : fault ? 'Not working' : 'Working');
    setText($('wifi'), db === null ? 'Unknown'
      : `${db >= -60 ? 'Strong' : db >= -70 ? 'Good' : db >= -80 ? 'Weak' : 'Very weak'}, ${deg(db, 0)} dBm`);
    setText($('uptime'), uptime === null ? 'Unknown' : ago(uptime));
    setText($('reason'), String(get('text_sensor/Last restart reason').value || 'Unknown'));
    const auto = String(get('text_sensor/Last automatic off').value || '');
    setText($('auto'), auto ? auto[0].toUpperCase() + auto.slice(1) : 'None since restart');
  }

  const move = (e) => { pointer = e.clientX - $('chart').getBoundingClientRect().left; point(); };
  $('chart').addEventListener('pointermove', move); $('chart').addEventListener('pointerdown', move);
  $('chart').addEventListener('pointerleave', () => { pointer = undefined; point(); });
  new ResizeObserver(render).observe($('now'));
  // EventSource gives up after some errors, and a dead Wi-Fi link raises none.
  setInterval(() => {
    render();
    if (isLost() && Date.now() - opened > 15e3) connect();
  }, 5000);
  // Asked for while someone is looking: refreshes the chart, keeps a proxy's
  // sign-in from running out, and notices when it has.
  setInterval(() => { if (!document.hidden) loadHistory(); }, 5 * 60e3);
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) return;
    if (isLost()) connect(); else loadHistory();
  });
  render();
  connect();
}
