// Behaviour of the robot on the start page. tests/test_alive.py runs it with the JavaScriptCore of macOS: jsc -m tests/test_alive.mjs -- FOLDER
globalThis.TextDecoder ??= class { decode(b) { let s = ''; for (let i = 0; i < b.length; i++) s += String.fromCharCode(b[i]); return s } }
globalThis.performance ??= { now: () => Date.now() }
const root = arguments[0] + '/'
const { readModel } = await import(root + 'alive/model.mjs'), { createMind, ACTS } = await import(root + 'alive/mind.mjs'), { lines } = await import(root + 'alive/lines.mjs'), { kindOf } = await import(root + 'alive/hands.mjs')
let bad = 0; const ok = (yes, what) => { if (!yes) { bad++; print('FAIL ' + what) } }
const model = readModel(read(root + 'alive/denbo.glb', 'binary')); let seed = 7
const random = () => (seed = (seed * 1664525 + 1013904223) >>> 0) / 4294967296
const DAY = new Date(2026, 4, 13, 11, 0), said = []
const make = (more = {}) => createMind(model, { random, lines, place: 'app', now: () => DAY, onLine: l => { if (l) said.push(l) }, ...more })
const run = (m, seconds, each = () => {}) => { let p; for (let i = 0; i < seconds * 30; i++) { each(i / 30, i); p = m.step(1 / 30) } return p }
const finite = p => p.world.every(w => Array.from(w).every(Number.isFinite)) && [...p.eye, ...p.lid].every(Number.isFinite)

// Every act ends, moves only by numbers, and every line names one that exists
for (const name of Object.keys(ACTS)) { const m = make({ talk: false }); run(m, 1); m.play(name, 1); let good = true; run(m, 10, () => { good &&= finite(m.pose()) }); ok(good, name + ' gives numbers'); ok(m.state().act !== name, name + ' ends') }
for (const l of lines) ok(!l.act || ACTS[l.act], 'act of "' + l.text + '"')

// A knock of a gesture that nobody asked for is told as such, so that it makes no sound; what a person does is told as asked for
{ const heard = []; const m = make({ talk: false, onEvent: (n, asked) => heard.push([n, asked]) }); run(m, 1); m.play('fold', 1); run(m, 10); const knocks = heard.filter(e => e[0] === 'knock'); ok(knocks.length && knocks.every(e => e[1] === false), 'a knock nobody asked for: ' + knocks); heard.length = 0; m.press(0, 3); m.release(); run(m, 1); ok(heard.some(e => e[0] === 'boop' && e[1] === true), 'a press is asked for: ' + heard) }

// He speaks after 8 to 12 seconds, then with longer pauses, a few in a row, then he dozes; any movement wakes him
{ said.length = 0; const at = []; let n = 0; const m = make(); let slept = 0
  run(m, 400, t => { if (said.length > n) { n = said.length; at.push(t) } if (m.state().asleep && !slept) slept = t })
  ok(at[0] >= 7.5 && at[0] <= 13, 'first line after ' + at[0]); ok(at.length >= 3 && at.length <= 7, at.length + ' lines in a row'); for (let i = 2; i < at.length; i++) ok(at[i] - at[i - 1] > (at[i - 1] - at[i - 2]) * .95, 'pauses grow ' + at)
  ok(slept > at.at(-1), 'he dozes after the last line'); m.pointer(3, 3, 5); run(m, 1.5); ok(!m.state().asleep, 'the pointer wakes him') }
// Never two alike in a row, only lines of this place, of this hour and this day
for (const place of ['app', 'website']) { let last = ''; const told = new Set(); for (let k = 0; k < 60; k++) { said.length = 0; const m = make({ place, told }); run(m, 70); for (const l of said) { ok(l.text !== last, 'twice in a row: ' + l.text); last = l.text
  const from = lines.filter(x => x.text === l.text); ok(from.some(x => [place, 'both'].includes(x.where)), place + ' says ' + l.text); ok(from.every(x => !x.when), 'wrong day or hour: ' + l.text) } } }
{ said.length = 0; const m = make({ talk: false }); run(m, 120); m.press(0, 3); m.release(); run(m, 3); ok(!said.length, 'he talks though he should not') }
{ said.length = 0; const m = make(); m.set({ busy: true }); run(m, 60); ok(!said.length, 'he talks while a model answers'); ok(!m.state().act, 'he acts while a model answers') }
{ said.length = 0; const m = make(); m.text([1, -5]); run(m, 40, (t, i) => { if (i % 9 === 0) m.key('key', true) }); ok(!said.length, 'he talks while somebody types') }

// Click, many clicks, petting
{ const m = make(); run(m, 2); ok(m.press(0, 3), 'a click on him counts'); m.release(); m.step(1 / 30); ok(m.state().act, 'a click is answered with the next picture') }
{ const m = make(); run(m, 2); const acts = new Set(); run(m, 7, (t, i) => { if (i % 12 === 0) { m.press(0, 3); m.release() } acts.add(m.state().act) }); ok([...acts].some(a => a.startsWith('offended')), 'poked many times: ' + [...acts]) }

// A key is never more than its kind
ok(['a', 'Z', '7', 'é', '?', '你', 'Dead', 'Process'].every(k => kindOf(k) === 'key') && kindOf(' ') === 'space' && kindOf('Backspace') === 'delete' && kindOf('Enter') === 'return' && ['Shift', 'Tab', 'Escape', 'F5', 'ArrowLeft'].every(k => kindOf(k) === ''), 'kinds of keys')

// The limits of his joints hold whatever happens together (that no parts cross inside them was measured on the model)
{ const turn = (j, q) => { const b = model.joints[model.by[j]].turn, d = -b[0] * q[0] - b[1] * q[1] - b[2] * q[2] - b[3] * q[3]; return 2 * Math.acos(Math.min(1, Math.abs(d))) * 180 / Math.PI }
  const most = { lidL: 9.1, lidR: 11.1, finA: 23.1, finB: 2.1, finC: 40.1, splayL: 38, splayR: 38 }
  for (let k = 0; k < 6; k++) { const m = make({ talk: false }); run(m, 25, (t, i) => { if (i % 10 === 0) { const r = random(); if (r < .3) m.press(random() * 4 - 2, random() * 6); else if (r < .5) m.release(); else if (r < .7) m.play(Object.keys(ACTS)[Math.floor(random() * Object.keys(ACTS).length)], random() < .5 ? 1 : -1); else if (r < .85) m.pointer(random() * 16 - 8, random() * 12 - 4, random() * 90); else m.scroll(random() * 200 - 100) }
    const p = m.pose(); if (m.state().fold === 1 || m.state().fold === undefined) for (const j in most) ok(turn(j, p.turns[model.by[j]]) <= most[j], j + ' turned by ' + turn(j, p.turns[model.by[j]]).toFixed(1)) }) } }

// ---- alive.js with stand-ins for the page: when he moves, when he stands, and what he is told
{
  const calls = [], made = [], timers = []; let options = null, running = false, sound = 0, works = true
  let carried = false
  const fake = { createDenbo: (c, b, o) => { if (!works) return null; if (works === 'throws') throw Error('no context'); made.push(1); options = o; running = false; return new Proxy({ state: () => ({ carried }), running: () => running, start: () => { running = true }, pause: () => { running = false }, stop: () => { running = false; calls.push(['stop']) }, clicked: () => 'A question?' }, { get: (t, n) => t[n] ?? ((...a) => { calls.push([n, ...a]) }) }) },
    giveHands: () => () => {}, lines, createSounds: async () => ({ play: () => { sound++ }, quiet() {} }) }
  const element = () => { const e = { children: [], dataset: {}, style: { setProperty() {} }, isConnected: true, className: '', listeners: {}, set: new Set(), parentNode: null, classList: { add: (...n) => n.forEach(x => e.set.add(x)), remove: (...n) => n.forEach(x => e.set.delete(x)), contains: n => e.set.has(n) },
    append(x) { x.parentNode = e; e.children.push(x) }, remove() { if (e.parentNode) e.parentNode.children = e.parentNode.children.filter(x => x !== e); e.parentNode = null }, getBoundingClientRect: () => ({ left: 0, top: 100, right: 200, bottom: 300, width: 200, height: 200 }), contains: () => true, addEventListener(n, f) { e.listeners[n] = f }, querySelector: () => null, focus() {} }; return e }
  const doc = {}; let suspended = 0, wide = 200; let seen = null, dead = null, focus = true, hidden = false, still = false; const choice = { alive: 'Lively', figure: 'Full', size: 'Medium', chatter: 'On', sounds: 'Off' }, prefs = { power: 'Automatic' }
  const page = { q: Object.assign(element(), { value: '' }), chat: Object.assign(element(), { getBoundingClientRect: () => ({ left: 0, top: 0, right: 900, bottom: 700, width: 900, height: 700 }) }), modal: { open: false }, filled: [], busy: false }
  const env = { charPref: (w, k) => choice[k], calm: () => still, prefs, busy: false, charNow: {}, charPose: () => {}, $: n => n === 'setupBar' ? null : { textContent: '' }, q: page.q, chat: page.chat, modal: page.modal, fill: t => page.filled.push(t), atob: () => '', getComputedStyle: () => ({ backgroundColor: 'rgb(250, 250, 250)' }), devicePixelRatio: 2, innerWidth: 1200, 
    document: { createElement: element, body: element(), documentElement: element(), hasFocus: () => focus, get hidden() { return hidden }, addEventListener(n, f) { doc[n] = f }, activeElement: null }, addEventListener() {}, matchMedia: () => ({ addEventListener() {} }), IntersectionObserver: class { constructor(f) { seen = f } observe() {} disconnect() {} }, MutationObserver: class { observe() {} },
    setTimeout: f => { timers.push(f); return timers.length }, clearTimeout: i => { if (i) timers[i - 1] = null }, queueMicrotask: f => f(), console: { warn() {} }, AudioContext: class { async resume() {} async suspend() { suspended++ } } }
  const code = read(root + 'alive.js').replace('/*DENBO*/null', 'fake'), start = () => { made.length = calls.length = timers.length = 0; running = false; return new Function('fake', ...Object.keys(env), code + '\nreturn{alive,aliveIn,aliveCheck,aliveSay,aliveSound,denboDoes,aliveText}')(fake, ...Object.values(env)) }
  const spot = () => Object.assign(element(), { dataset: { kind: 'full', px: '132' } }), tick = () => { const all = timers.splice(0); all.forEach(f => f?.()) }
  const stands = s => !running && !s.set.has('drawn') && !s.children.length, lives = s => running && s.set.has('drawn') && s.children.length === 1
  const show = app => { const s = spot(), yes = app.aliveIn(s, 'mascot'); if (yes) { seen([{ isIntersecting: true }]); tick() } return [s, yes] }
  { const app = start(), [s, yes] = show(app); ok(yes && made.length === 1 && running && s.set.has('drawn'), 'he is alive on the start page')
    hidden = true; app.aliveCheck(); ok(!running, 'hidden window: he stands'); hidden = false; app.aliveCheck(); ok(running, 'he goes on')
    focus = false; app.aliveCheck(); ok(!running, 'another app in front: he stands'); focus = true; page.modal.open = true; app.aliveCheck(); ok(!running, 'a window over him: he stands'); page.modal.open = false; app.aliveCheck()
    seen([{ isIntersecting: false }]); ok(!running, 'scrolled away: he stands'); seen([{ isIntersecting: true }]); ok(running, 'and goes on')
    const second = spot(); app.aliveIn(second, 'mascot'); ok(made.length === 1 && second.children.length === 1 && second.set.has('drawn') && running, 'a page drawn again keeps him')
    calls.length = 0; env.document.activeElement = page.q; page.q.value = 'my secret words'; page.q.listeners.input(); ok(!JSON.stringify(calls).includes('secret') && calls.some(c => c[0] === 'text'), 'of the text he learns only the place')
    app.aliveSay({ text: 'Hm?', ask: 'A question?' }); const b = app.alive.say; ok(b, 'the bubble'); if (b) { page.q.value = ''; b.onclick(); ok(page.filled.join() === 'A question?', 'a click on the bubble only fills the box') }
    page.q.value = 'mine'; app.aliveSay({ text: 'Hm?', ask: 'A question?' }); app.alive.say?.onclick(); ok(page.filled.length === 1, 'what somebody wrote stays')
    await app.aliveSound('hop', 1, true); ok(!sound, 'no sound without the switch'); choice.sounds = 'On'; await app.aliveSound('hop', 1, false); ok(!sound, 'no sound by himself'); await app.aliveSound('hop', 1, true); ok(sound === 1, 'a sound with the switch'); await options.onEvent('knock', false); ok(sound === 1, 'no knock that nobody asked for'); choice.sounds = 'Off'
    carried = true; tick(); ok(!suspended, 'while he is carried his hum goes on'); carried = false; tick(); ok(suspended === 1, 'a few seconds after the last sound the sound device is let go: ' + suspended); tick(); ok(suspended === 1, 'once')
    // a press on him leaves the keyboard where it is and marks no words; Space in an empty message box is his hop
    let kept = false; const event = more => ({ target: second, preventDefault() { kept = true }, ...more }); second.closest = () => null; doc.mousedown?.(event()); ok(kept, 'a press on him leaves the keyboard in the message box')
    second.contains = () => false; kept = false; doc.mousedown?.(event()); ok(!kept, 'a press elsewhere is as always'); second.contains = () => true
    env.document.activeElement = page.q; page.q.value = ''; calls.length = kept = 0; page.q.listeners.keydown?.(event({ key: ' ' })); ok(kept && calls.some(c => c[0] === 'key' && c[1] === 'space' && c[2] === false), 'Space in the empty message box: he hops')
    for (const [value, more, what] of [['a', { key: ' ' }, 'after a word Space is a space'], ['', { key: ' ', keyCode: 229 }, 'nor while characters are chosen'], ['', { key: ' ', metaKey: true }, 'nor with Command'], ['', { key: 'a' }, 'other keys write']]) { page.q.value = value; calls.length = kept = 0; page.q.listeners.keydown?.(event(more)); ok(!kept && !calls.length, what) }
    page.q.value = ''; hidden = true; app.aliveCheck(); kept = false; page.q.listeners.keydown?.(event({ key: ' ' })); ok(!kept, 'when he stands, Space is a space'); hidden = false; app.aliveCheck()
    // his bubble gets narrower at the edge, or he says nothing
    const make_ = env.document.createElement; for (const [room, says, most] of [[300, true, '210px'], [150, true, '150px'], [100, false, '']]) { env.document.createElement = t => { const e = make_(t); e.getBoundingClientRect = () => { const w = Math.min(210, parseFloat(e.style.maxWidth) || 210), left = 900 - 8 - room; return { left, right: left + (e.style.animation === 'none' ? w : w * .7), top: 20, bottom: 60, width: w } }; return e }; app.aliveSay({ text: 'Hm?' }); ok(!!app.alive.say === says && (!says || app.alive.say.style.maxWidth === most), 'room of ' + room + ': ' + app.alive.say?.style.maxWidth) } env.document.createElement = make_; app.aliveQuiet?.()
    app.denboDoes('progress', .4); app.denboDoes('done'); ok(calls.some(c => c[0] === 'does' && c[1] === 'progress') && calls.some(c => c[0] === 'does' && c[1] === 'done'), 'the download')
    focus = false; app.aliveCheck(); tick(); ok(!app.alive.denbo && stands(second), 'away for two minutes: the drawing stands in his place'); focus = true; app.aliveCheck(); tick(); ok(made.length === 2 && lives(second), 'somebody is back: he is alive again')
    for (const n of [1, 2]) { options.onLost(); ok(stands(second), 'WebGL2 lost: the drawing stands there'); app.aliveCheck(); ok(stands(second), 'no new try at once'); tick(); tick(); ok(lives(second), 'try ' + n + ' brings him back') }
    options.onLost(); tick(); tick(); ok(stands(second) && !app.aliveIn(spot(), 'mascot'), 'lost three times: he stays a drawing') }
  // Trouble in the first moment. The drawing is there from the beginning and goes only when he is really there.
  { const app = start(), s = spot(); app.aliveIn(s, 'mascot'); ok(stands(s), 'before his first picture the drawing stands there'); tick(); ok(s.set.has('drawn') && !running, 'made before anybody can see him: he is there and stands'); seen([{ isIntersecting: true }]); ok(lives(s), 'and moves when he is seen') }
  { const app = start(); focus = false; const s = spot(); app.aliveIn(s, 'mascot'); seen([{ isIntersecting: true }]); for (let i = 0; i < 4; i++) app.aliveCheck(); tick(); ok(made.length === 1 && s.set.has('drawn') && !running, 'opened behind another app'); focus = true; app.aliveCheck(); ok(lives(s), 'and then brought to the front') }
  { works = 'throws'; const app = start(), [s] = show(app); ok(stands(s) && !app.alive.broken, 'the first try fails: the drawing'); works = true; tick(); tick(); ok(lives(s), 'the second try brings him'); options.onLost(); works = 'throws'; for (let i = 0; i < 6; i++) tick(); ok(app.alive.broken && stands(s) && !timers.some(Boolean), 'after that he stays a drawing, and nothing tries again'); works = true }
  { const app = start(), late = spot(); late.isConnected = false; app.aliveIn(late, 'mascot'); tick(); ok(!made.length, 'not in the page yet'); late.isConnected = true; seen([{ isIntersecting: true }]); tick(); ok(lives(late), 'a place that comes into the page later')
    const next = spot(); next.isConnected = false; app.aliveIn(next, 'mascot'); next.isConnected = true; seen([{ isIntersecting: true }]); ok(lives(next), 'the same with him already made') }
  for (const [what, on, off] of [['Reduce motion', () => { still = true }, () => { still = false }], ['Battery saver', () => { prefs.power = 'Battery saver' }, () => { prefs.power = 'Automatic' }], ...['Still', 'Small', 'Hidden'].map(v => ['How he appears: ' + v, () => { choice.figure = v }, () => { choice.figure = 'Full' }]), ['Still', () => { choice.alive = 'Still' }, () => { choice.alive = 'Lively' }]]) {
    on(); let app = start(), [, yes] = show(app); ok(!yes && !made.length && !running, what + ': only the drawing'); off(); app = start(); const [s] = show(app); ok(running, 'he moves without ' + what); on(); app.aliveCheck(); ok(!running && !s.set.has('drawn') && !s.children.length, what + ' chosen while he moves'); off() }
  // Whatever happens in whatever order: in the place that is shown stands either the drawing or he himself, never neither and never both.
  for (let k = 0; k < 400; k++) {
    works = true; focus = true; hidden = false; still = false; page.modal.open = false; choice.alive = 'Lively'; const app = start(), did = []; let [s] = show(app), good = true
    const ways = { hide: () => { hidden = true; app.aliveCheck() }, show: () => { hidden = false; app.aliveCheck() }, behind: () => { focus = false; app.aliveCheck() }, front: () => { focus = true; app.aliveCheck() }, lose: () => { if (app.alive.denbo) options.onLost() }, away: () => seen([{ isIntersecting: false }]), near: () => seen([{ isIntersecting: true }]),
      time: tick, chat: () => { s.isConnected = false; s = spot(); app.aliveIn(s, 'mascot') }, leave: () => { s.isConnected = false; app.aliveCheck() }, fails: () => { works = random() < .5 ? 'throws' : true }, cover: () => { page.modal.open = !page.modal.open; app.aliveCheck() }, calm: () => { still = !still; app.aliveCheck() } }
    for (let i = 0; i < 25 && good; i++) { const n = Object.keys(ways)[Math.floor(random() * Object.keys(ways).length)]; did.push(n); ways[n](); if (!s.isConnected) { s = spot(); app.aliveIn(s, 'mascot') } const there = s.children.length === 1 && s.children[0] === app.alive.canvas; good = s.set.has('drawn') === there && (!running || there) }
    ok(good, 'neither or both after ' + did.join(' ')); if (!good) break
    works = true; focus = true; hidden = still = page.modal.open = false; if (app.alive.spot !== s) { s = spot(); app.aliveIn(s, 'mascot') } app.aliveCheck(); seen([{ isIntersecting: true }]); tick(); tick(); app.aliveCheck(); tick(); ok(app.alive.broken ? stands(s) : lives(s), 'afterwards he is alive, or for good a drawing: ' + did.join(' ') + JSON.stringify([app.alive.lost, app.alive.broken]))
  }
  page.modal.open = false; still = false
  works = false; const app = start(), [s] = show(app); ok(app.alive.broken && stands(s), 'without WebGL2 the drawing stands there')
}
// the hands: Control and a click is the menu of macOS, his place is read each time, and Space also counts when only the chat has the keyboard
{
  const { giveHands } = await import(root + 'alive/hands.mjs'), on = {}, told = []; let left = 0; const target = { addEventListener: (n, f) => { (on[n] ??= []).push(f) } }, canvas = { getBoundingClientRect: () => ({ left, top: 0, width: 100, height: 100 }) }
  globalThis.window = target; globalThis.document = { documentElement: target, querySelector: () => null }; globalThis.requestAnimationFrame = f => f(); globalThis.AbortController ??= class { signal = null; abort() {} }
  giveHands({ press: (...p) => { told.push(['press', ...p]); return 'eye' }, pointer: (...p) => told.push(['pointer', ...p]), elsewhere() {}, release() {}, key: (...k) => told.push(['key', ...k]), scroll() {}, leave() {} }, canvas, { inside: { contains: () => true } })
  const go = (n, e) => on[n].forEach(f => f({ clientX: 50, clientY: 50, isPrimary: true, button: 0, preventDefault() {}, target: { closest: () => null }, ...e }))
  go('pointerdown', { ctrlKey: true }); ok(!told.length, 'Control and a click does not lift him'); go('pointerdown', {}); ok(told[0]?.[0] === 'press', 'a click does'); told.length = 0
  go('pointermove', {}); left = -50; go('pointermove', {}); ok(told[0][1] === .5 && told[1][1] === 1, 'he moved with the page and still feels the pointer: ' + JSON.stringify(told)); told.length = 0
  const chat = { id: 'chat', closest: s => s.split(',').some(p => p.trim().startsWith('[tabindex]') && !p.includes(':not(#chat)')) ? chat : null }; go('keydown', { key: ' ', target: chat }); ok(told[0]?.[1] === 'space', 'Space with the keyboard in the chat: he hops')
}
print(bad ? 'FAILED ' + bad : 'DONE alive')
if (bad) quit(1)
