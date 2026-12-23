import assert from 'node:assert'
import { LIGHT, DARK, ACCENTS, tokens, contrast, clean } from './themes.js'
let n = 0
for (const theme of [...LIGHT, ...DARK]) for (const a of [...ACCENTS.map(x => x[0]), '#ffff00', '#000000', '#ffffff', '#808080']) {
  const t = tokens(theme, a), where = theme[1] + ' ' + a
  for (const g of [t.bg, t.tint]) for (const k of ['ink', 'acc', 'mut', 'warn', 'bad']) assert(contrast(t[k], g) >= 4.5, `${where}: ${k} on ${g} is ${contrast(t[k], g).toFixed(2)}`)
  assert(contrast(t['acc-ink'], t.acc) >= 4.5, where + ' button'); assert(contrast(t.edge, t.bg) >= 3, where + ' edge'); n++
}
assert.deepEqual(clean({ mode: 'x', light: 'nope', accent: 'red;}', size: 999, font: 'A";b' }), { mode: 'system', light: 'proof', dark: 'proof', accent: '', font: 'Ab', size: 16 })
assert.equal(clean(null).size, 16); assert.equal(clean('x').mode, 'system')
console.log(n, 'theme and accent pairs readable')
