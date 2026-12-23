// Runs apart from the page's own scripts. Describes what a person would see and acts on one numbered control at a time.
const S = window.denbox ||= { n: 0, refs: new Map(), ids: new WeakMap() }
const squash = (t, n = 160) => String(t || '').replace(/\s+/g, ' ').trim().slice(0, n)
const SECRET = /passw|passcode|card.?(num|no)|\bcvv|\bcvc|security.?code|\biban|routing|account.?num|\bssn\b|social.?security|passport|\bpin\b|\botp\b|one.?time|verification.?code|seed.?phrase|private.?key|api.?key|secret/i
const shown = e => { if (!e.checkVisibility({ opacityProperty: true, visibilityProperty: true, contentVisibilityAuto: true })) return false; let r = e.getBoundingClientRect(); return r.right + scrollX > 0 && r.bottom + scrollY > 0 && r.left < innerWidth + 4000 }
const sized = e => { let r = e.getBoundingClientRect(); return r.width > 2 && r.height > 2 }
function kindOf(e) {
  let t = e.localName, r = e.getAttribute('role') || ''
  if (t === 'input') return ({ checkbox: 'tick box', radio: 'tick box', submit: 'button', button: 'button', image: 'button', reset: 'button', file: 'file picker', hidden: '' })[e.type] ?? 'text field'
  if (t === 'textarea' || e.isContentEditable && !e.parentElement?.isContentEditable || r === 'textbox' || r === 'searchbox') return 'text field'
  if (t === 'select') return 'list'
  if (t === 'a' && e.href || t === 'area' && e.href) return /^https?:/.test(e.href) ? 'link' : 'button'
  if (t === 'button' || t === 'summary' || ['button', 'link', 'tab', 'menuitem', 'checkbox', 'radio', 'switch', 'option'].includes(r) || e.hasAttribute('onclick')) return 'button'
  return ''
}
// A label that wraps its control should not repeat the control's own choices or text.
const caption = l => { if (!l) return ''; if (!l.querySelector('select,textarea,button,[contenteditable]')) return l.innerText; let c = l.cloneNode(true); for (let x of c.querySelectorAll('select,textarea,button,[contenteditable],script,style')) x.remove(); return c.textContent }
function labelOf(e) {
  let by = (e.getAttribute('aria-labelledby') || '').split(/\s+/).filter(Boolean).map(i => e.getRootNode().getElementById?.(i)?.innerText).join(' ')
  let button = e.localName === 'input' && ['submit', 'button', 'reset'].includes(e.type)
  return squash(e.getAttribute('aria-label') || by || (button ? e.value || e.type : '') || caption(e.labels?.[0]) || (['input', 'select', 'textarea'].includes(e.localName) || e.isContentEditable ? '' : e.innerText) || e.querySelector?.('img[alt]')?.alt || e.alt || e.title || e.placeholder || e.name || e.id)
}
const secretField = e => e.type === 'password' || /cc-|password|one-time/.test(e.autocomplete || '') || SECRET.test([e.name, e.id, labelOf(e), e.placeholder].join(' ').replace(/([a-z])([A-Z])/g, '$1 $2'))
const valueOf = e => e.type === 'checkbox' || e.type === 'radio' ? (e.checked ? 'on' : 'off') : e.localName === 'select' ? squash(e.selectedOptions[0]?.text) : squash(e.isContentEditable ? e.innerText : e.value, 2000)
const refOf = e => { let n = S.ids.get(e); if (!n) { n = ++S.n; S.ids.set(e, n); S.refs.set(n, new WeakRef(e)) } return n }
function describe(e) {
  let kind = kindOf(e), d = { kind, label: labelOf(e) }, form = e.form || e.closest('form')
  if (kind === 'link') { d.href = e.href; return d }
  if (kind === 'text field' || kind === 'list' || kind === 'tick box') { d.secret = secretField(e); d.value = d.secret ? (valueOf(e) ? '[hidden]' : '') : valueOf(e) }
  if (kind === 'list') d.options = [...e.options].slice(0, 80).map(o => squash(o.text, 80))
  if (form) {
    d.submit = kind !== 'button' || (e.localName === 'input' ? ['submit', 'image'].includes(e.type) : e.localName === 'button' && e.type === 'submit')
    d.to = new URL(e.getAttribute('formaction') || form.getAttribute('action') || location.href, document.baseURI).href
    d.fields = [...form.elements].filter(x => kindOf(x) && kindOf(x) !== 'button' && x.type !== 'file').slice(0, 60).map(x => [labelOf(x) || x.type, secretField(x) ? (valueOf(x) ? '[hidden]' : '') : valueOf(x).slice(0, 300)]).filter(f => f[1] && f[1] !== 'off')
  }
  if (e.matches(':disabled') || e.getAttribute('aria-disabled') === 'true') d.off = true
  return d
}
// The controls just before and after this one. If neither is the same any more, it stands in another place.
function near(e) {
  let all = [...e.getRootNode().querySelectorAll('a,area,button,input,select,summary,textarea,[role],[onclick],[contenteditable]')].filter(x => x === e || kindOf(x) && shown(x)), i = all.indexOf(e)
  return [all[i - 1], all[i + 1]].map(x => x ? kindOf(x) + ' ' + labelOf(x) : '')
}
// Whether something else would get a click at every point of the control that can be seen.
function covered(e) {
  let r = e.getBoundingClientRect(), root = e.getRootNode(), any = false, own = h => h === e || e.contains(h) || h.contains(e) || [...e.labels || []].some(l => l.contains(h))
  for (let [x, y] of [[.5, .5], [.2, .5], [.8, .5], [.5, .2], [.5, .8]]) { let h = root.elementFromPoint(r.left + r.width * x, r.top + r.height * y); if (!h) continue; if (own(h)) return false; any = true }
  return any
}
function read() {
  let out = [], frames = new Set(), gate = false
  const walk = n => {
    if (n.nodeType === 3) { let t = n.data.replace(/\s+/g, ' '); if (t.trim()) out.push(t); return }
    if (n.nodeType !== 1 || ['script', 'style', 'noscript', 'template', 'svg', 'head', 'canvas'].includes(n.localName)) return
    if (n.localName === 'iframe') { let h = ''; try { h = new URL(n.src).host } catch { } if (/recaptcha|hcaptcha|turnstile|challenges\.cloudflare|arkoselabs|captcha/i.test(n.src)) gate = true; if (h && sized(n) && shown(n)) frames.add(h); return }
    if (getComputedStyle(n).display !== 'contents' && !shown(n)) return
    if (parseFloat(getComputedStyle(n).fontSize) < 5) return
    let k = kindOf(n)
    if (k) {
      let d = describe(n), r = refOf(n); if (!d.label && k === 'button' && !sized(n)) return
      out.push(` [${r} ${k} "${d.label}"` + (d.secret ? ', private: only the owner fills it' : d.value ? ` = "${d.value.slice(0, 200)}"` : '') + (k === 'list' ? ' options: ' + d.options.slice(0, 25).join(' | ') : '') + (d.off ? ', switched off' : '') + '] '); return
    }
    let block = !/^(inline|contents)/.test(getComputedStyle(n).display)
    if (block) out.push('\n'); if (/^h[1-6]$/.test(n.localName)) out.push('# '); else if (n.localName === 'li') out.push('- '); else if (n.localName === 'img' && n.alt) out.push(`[picture: ${squash(n.alt)}]`)
    for (let c of (n.shadowRoot || n).childNodes) walk(c); if (n.localName === 'td' || n.localName === 'th') out.push(' | '); if (block) out.push('\n')
  }
  if (document.body) walk(document.body)
  return { text: out.join('').replace(/[ \t]*\n[ \t]*/g, '\n').replace(/\n{2,}/g, '\n').trim(), frames: [...frames], gate: gate || !!document.querySelector('.g-recaptcha,.h-captcha,.cf-turnstile') }
}
const found = r => { let e = S.refs.get(r)?.deref(); return e?.isConnected && shown(e) ? e : null }
if (op === 'read') return read()
let e = found(ref); if (!e) return { gone: true }
if (op === 'describe') return { ...describe(e), at: location.href, near: near(e) }
// What the owner agreed to must still be what is there: the same page, the same control with the same name and content, in the same place.
const asked = JSON.parse(expect), same = () => { let n = near(e); return e.isConnected && shown(e) && location.href === asked.at && JSON.stringify(describe(e)) === JSON.stringify(asked.was) && (n[0] === asked.near[0] || n[1] === asked.near[1]) }
if (!same()) return { changed: true }
e.scrollIntoView({ block: 'center' }); let old = e.style.outline; e.style.outline = '3px solid #375dc5'; await new Promise(r => setTimeout(r, 350)); e.style.outline = old
if (!same()) return { changed: true }
if (covered(e)) return { covered: true }
if (op === 'click') { if (e.localName === 'a' && e.target) e.target = '_self'; e.focus?.(); e.click() }
else if (op === 'enter') { let f = e.form; if (!f) return { noform: true }; f.requestSubmit() }
else if (op === 'fill') {
  if (secretField(e)) return { secret: true }; e.focus()
  if (e.localName === 'select') { let o = [...e.options].find(o => squash(o.text) === squash(value)) || [...e.options].find(o => o.value === value); if (!o) return { nooption: true }; e.value = o.value }
  else if (e.isContentEditable) e.textContent = value
  else Object.getOwnPropertyDescriptor(e.localName === 'textarea' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype, 'value').set.call(e, value)
  e.dispatchEvent(new InputEvent('input', { bubbles: true, data: value })); e.dispatchEvent(new Event('change', { bubbles: true }))
}
return { ok: true, now: describe(e).value }
