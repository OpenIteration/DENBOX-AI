// Runs apart from the page's own scripts. Describes what a person would see and acts on one numbered control at a time.
const S = window.denbox ||= { n: 0, refs: new Map(), ids: new WeakMap(), once: new WeakSet() }
// The words of a name with one blank around each, and the number of a card or account by its look. labels.py has both too (tests/test_labels.py compares
// them) and hands over `secrets`: words for private fields in many languages, as a search over such words.
const part = t => t.replace(/\p{Cf}/gu, '').replace(/[^\p{L}\p{N}\p{M}]+/gu, ' '), SAME = { ł: 'l', ø: 'o', đ: 'd', ı: 'i', ß: 'ss', æ: 'ae', œ: 'oe', ς: 'σ' }
const wordsOf = t => ' ' + part(part(String(t)).replace(/([a-z])(?=[A-Z])/g, '$1 ').normalize('NFKD').replace(/[\u0300-\u036f\u0591-\u05c7\u064b-\u065f\u0670]/g, '').normalize('NFC').toLowerCase().replace(/i\u0307/g, 'i').replace(/[łøđıßæœς]/g, c => SAME[c])).trim() + ' '
function looksPrivate(t) {
  t = String(t).replace(/[\s.-]/g, '')
  if (/^(4\d{15}(\d{3})?|5[1-5]\d{14}|2[2-7]\d{14}|3[47]\d{13}|3(0[0-5]|[689]\d)\d{11}|35\d{14}|6\d{15}(\d{3})?)$/.test(t)) return new Set(t).size > 1 && [...t].reverse().reduce((s, c, i) => s + (i % 2 && c > 4 ? c * 2 - 9 : c * (1 + i % 2)), 0) % 10 === 0
  return /^[A-Za-z]{2}[0-9]{2}[A-Za-z0-9]{11,30}$/.test(t) && [...t.slice(4) + t.slice(0, 4)].reduce((r, c) => (r + String(parseInt(c, 36))) % 97, 0) === 1
}
if (op === 'words') return { words: wordsOf(value), private: looksPrivate(value) }
const squash = (t, n = 160) => String(t || '').replace(/\s+/g, ' ').trim().slice(0, n)
const SECRET = /passw|passcode|card.?(num|no)|\bcvv|\bcvc|security.?code|\biban|routing|account.?num|\bssn\b|social.?security|passport|\bpin\b|\botp\b|one.?time|verification.?code|seed.?phrase|private.?key|api.?key|secret/i
const shown = e => { if (!e.checkVisibility({ opacityProperty: true, visibilityProperty: true, contentVisibilityAuto: true })) return false; let r = e.getBoundingClientRect(); return r.right + scrollX > 0 && r.bottom + scrollY > 0 && r.left < innerWidth + 4000 }
const sized = e => { let r = e.getBoundingClientRect(); return r.width > 2 && r.height > 2 }
function kindOf(e) {
  let t = e.localName, r = e.getAttribute('role') || ''
  if (t === 'input') return ({ checkbox: 'tick box', radio: 'tick box', submit: 'button', button: 'button', image: 'button', reset: 'button', file: 'file picker', hidden: '' })[e.type] ?? 'text field'
  if (t === 'textarea' || e.isContentEditable && !e.parentElement?.isContentEditable || r === 'textbox' || r === 'searchbox') return 'text field'
  if (t === 'select') return 'list'
  if (t === 'a' && e.href || t === 'area' && e.href) return /^https?:/.test(e.href) && !/^#?!?$/.test(e.getAttribute('href') || '') ? 'link' : 'button'   // one that leads nowhere is there for the page's own script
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
const PRIVATE = secrets ? new RegExp(secrets) : null, asks = new Map(), names = t => { if (!t) return false; if (!asks.has(t)) asks.set(t, SECRET.test(t.replace(/([a-z])([A-Z])/g, '$1 $2')) || !!PRIVATE?.test(wordsOf(t))); return asks.get(t) }
const boxes = e => e.maxLength === 1 && [...e.getRootNode().querySelectorAll('input[maxlength="1"]')].length > 3   // one box for each sign of a code
// Private is what the page says to be, what is called so, what looks so, and what was a password before the page showed it.
const secretField = e => { if (e.type === 'password') S.once.add(e); return S.once.has(e) || /cc-|password|one-time/.test(e.autocomplete || '') || [e.name, e.id].some(t => t !== 'code' && names(t)) || [labelOf(e), e.placeholder].some(names) || boxes(e) || kindOf(e) === 'text field' && looksPrivate(whole(e)) }
const MOST = 4000   // as much of one field as is read. Typing replaces a whole field, so nothing is typed into a longer one
const whole = e => String((e.isContentEditable ? e.innerText : e.value) ?? '')
// Whether there is more in it than plain text of one look.
function rich(e) {
  if (!e.isContentEditable) return false
  if (e.querySelector('a,img,picture,video,audio,canvas,svg,table,ul,ol,iframe,object,input,select,textarea,button,hr,[contenteditable="false"]')) return true
  let looks = new Set(), w = document.createTreeWalker(e, NodeFilter.SHOW_TEXT)
  for (let n; n = w.nextNode();) if (n.data.trim()) { let s = getComputedStyle(n.parentElement); looks.add([s.fontWeight, s.fontStyle, s.fontSize, s.fontFamily, s.color, s.backgroundColor, s.textDecorationLine, s.verticalAlign].join()) }
  return looks.size > 1
}
const valueOf = e => e.type === 'checkbox' || e.type === 'radio' ? (e.checked ? 'on' : 'off') : e.localName === 'select' ? squash(e.selectedOptions[0]?.text) : squash(whole(e), 20000)
const refOf = e => { let n = S.ids.get(e); if (!n) { n = ++S.n; S.ids.set(e, n); S.refs.set(n, new WeakRef(e)) } return n }
function describe(e) {
  let kind = kindOf(e), d = { kind, label: labelOf(e) }, form = e.form || e.closest('form')
  if (kind === 'link') { d.href = e.href; return d }
  if (kind === 'text field' || kind === 'list' || kind === 'tick box') { d.secret = secretField(e); d.value = d.secret ? (valueOf(e) ? '[hidden]' : '') : valueOf(e); if (kind === 'text field' && !d.secret) { if (whole(e).length > MOST) d.long = true; if (rich(e)) d.rich = true } }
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
// The text of a field as it is, with its line breaks: whoever types gives back all of it.
const held = t => t.trim() ? ` = "${t.slice(0, MOST).replace(/\r?\n/g, '\u2028')}"` + (t.length > MOST ? `, cut here: the field holds ${t.length - MOST} more characters` : '') : ''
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
      out.push(` [${r} ${k} "${d.label}"` + (d.secret ? ', private: only the owner fills it' : k === 'text field' ? held(whole(n)) : d.value ? ` = "${d.value.slice(0, 200)}"` : '') + (k === 'list' ? ' options: ' + d.options.slice(0, 25).join(' | ') : '') + (d.off ? ', switched off' : '') + '] '); return
    }
    let block = !/^(inline|contents)/.test(getComputedStyle(n).display)
    if (block) out.push('\n'); if (/^h[1-6]$/.test(n.localName)) out.push('# '); else if (n.localName === 'li') out.push('- '); else if (n.localName === 'img' && n.alt) out.push(`[picture: ${squash(n.alt)}]`)
    for (let c of (n.shadowRoot || n).childNodes) walk(c); if (n.localName === 'td' || n.localName === 'th') out.push(' | '); if (block) out.push('\n')
  }
  if (document.body) walk(document.body)
  return { text: out.join('').replace(/[ \t]*\n[ \t]*/g, '\n').replace(/\n{2,}/g, '\n').replace(/\u2028/g, '\n').trim(), frames: [...frames], gate: gate || !!document.querySelector('.g-recaptcha,.h-captcha,.cf-turnstile') }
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
  else if (e.isContentEditable) e.innerText = value
  else Object.getOwnPropertyDescriptor(e.localName === 'textarea' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype, 'value').set.call(e, value)
  e.dispatchEvent(new InputEvent('input', { bubbles: true, data: value })); e.dispatchEvent(new Event('change', { bubbles: true }))
}
return { ok: true, now: describe(e).value }
