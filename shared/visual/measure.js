// What a person sees of the named parts of a page, as numbers and words. Runs in the page: in a browser, WKWebView or WebView2.
// Colours are not kept, only whether the page is light or dark. Nothing is changed.
(parts, text) => {
 const round = n => Math.round(n * 10) / 10
 // Something in a list that scrolls may be further down. In a list without room for a single line it can never be seen.
 const room = e => { for (let b = e.parentElement; b; b = b.parentElement) if (getComputedStyle(b).overflowY !== 'visible' && b.clientHeight < 12) return false; return true }
 const shown = e => { const r = e.getBoundingClientRect(), s = getComputedStyle(e); return r.width > 1 && r.height > 1 && s.visibility !== 'hidden' && +s.opacity > .05 && room(e) }
 const paint = document.createElement('canvas').getContext('2d', { willReadFrequently: true })
 const light = c => { paint.clearRect(0, 0, 1, 1); paint.fillStyle = c; paint.fillRect(0, 0, 1, 1); const [r, g, b, a] = paint.getImageData(0, 0, 1, 1).data; return a < 128 ? null : (.2126 * r + .7152 * g + .0722 * b) / 255 }
 const lines = e => {
  const all = document.createRange(), size = parseFloat(getComputedStyle(e).fontSize); all.selectNodeContents(e)
  const tops = [...all.getClientRects()].filter(r => r.width > 1).map(r => (r.top + r.bottom) / 2).sort((a, b) => a - b)
  return tops.filter((t, i) => !i || t - tops[i - 1] > size / 2).length
 }
 // Browsers disagree about the innerText of clipped lists, so the words are collected here.
 const words = e => { const w = document.createTreeWalker(e, NodeFilter.SHOW_TEXT), all = []; while (w.nextNode()) if (w.currentNode.parentElement.checkVisibility()) all.push(w.currentNode.data); return all.join(' ') }
 const out = { view: [innerWidth, innerHeight], sideways: Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) > innerWidth + 1, scheme: null, moves: [], parts: {} }
 for (const [name, find] of Object.entries(parts)) {
  const e = [...document.querySelectorAll(find)].find(shown); if (!e) continue
  const r = e.getBoundingClientRect(), s = getComputedStyle(e), says = (e.matches('input,textarea') ? e.value : words(e)).replace(/\s+/g, ' ').trim()
  out.parts[name] = { box: [r.left, r.top, r.width, r.height].map(round), size: round(parseFloat(s.fontSize)), lines: says ? lines(e) : 0, says: says.slice(0, 60), length: says.length, cut: s.overflowX !== 'visible' && e.scrollWidth > e.clientWidth + 1 }
  if (name === text) {
   let b = e, back = null; while (b && back === null) { back = light(getComputedStyle(b).backgroundColor); b = b.parentElement }
   out.scheme = (back ?? 1) > light(s.color) ? 'light' : 'dark'
  }
 }
 const called = e => e ? (e.id ? '#' + e.id : e.classList?.[0] ? '.' + e.classList[0] : e.tagName.toLowerCase()) : '?'
 const moves = document.getAnimations().filter(a => a.playState === 'running').map(a => called(a.effect?.target))
 for (const e of document.querySelectorAll('*')) if (getComputedStyle(e).scrollBehavior === 'smooth') moves.push(called(e) + ' scrolls smoothly')
 out.moves = [...new Set(moves)].sort()
 return out
}
