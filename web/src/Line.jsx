import React from 'react'

/* Example only: word positions of one 11 pt line, in points. */
export const EXAMPLE = [['Name', 0, 26.3, 0], ['two', 29, 45.5, .3], ['sources', 48.3, 81.2, .3], ['of', 84, 93.2, 0], ['clean', 95.9, 119.1, .3], ['energy.', 121.9, 154.5, .3]]
  .map(([text, x0, x1, shift]) => ({ text, x0, x1, shift, marked: shift > 0 }))

const MM = 72 / 25.4, most = 8      // words shown: more would be too small to read
const fits = w => w.marked && Math.abs(w.shift || 0) >= .08

/* One printed line set twice, as issued unmarked and as measured on the leak, with every shift drawn larger. */
export default function Line({ words, second = 'Leaked copy' }) {
  let from = 0, best = -1
  for (let i = 0; i + Math.min(most, words.length) <= words.length; i++) { const n = words.slice(i, i + most).filter(fits).length; if (n > best) { best = n; from = i } }
  const part = words.slice(from, from + most), left = part[0].x0
  // As large as possible without letting two words touch.
  let times = 10
  const clear = k => part.every((w, i) => !i || w.x0 + (w.shift || 0) * k - part[i - 1].x1 - (part[i - 1].shift || 0) * k >= 1)
  while (times > 1 && !clear(times)) times--
  const width = Math.max(150, part.at(-1).x1 - left + 6), end = Math.floor(width / MM)
  const text = (w, y, dx, cls) => <text key={w.x0} className={cls} x={w.x0 - left + dx} y={y} textLength={w.x1 - w.x0} lengthAdjust="spacingAndGlyphs" style={{ '--d': -dx + 'px' }}>{w.text}</text>
  const said = part.filter(fits).map(w => `“${w.text}” ${w.shift > 0 ? '+' : '−'}${Math.abs(w.shift).toFixed(2)} points`).join(', ')
  return <figure className="line">
    <div className="line-scroll" tabIndex={0} aria-label="Enlarged line, scroll sideways if it is cut off"><div className="line-in">
      <div className="line-names" aria-hidden="true"><span>Original</span><span>{second}</span></div>
      <svg viewBox={`-1 0 ${width + 2} 47`} role="img" aria-label={`“${part.map(w => w.text).join(' ')}”. Moved words: ${said || 'none'}.`}>
        {part.filter(fits).map(w => <line key={w.x0} className="guide" x1={w.x0 - left} x2={w.x0 - left} y1="3" y2="39" />)}
        {part.map(w => text(w, 10.5, 0, 'exam'))}
        {part.map(w => text(w, 31, (w.shift || 0) * times, 'exam moved'))}
        {part.filter(fits).map(w => <g key={w.x0} className="tag" transform={`translate(${w.x0 - left} 15.2)`}><rect width="16.5" height="5.4" /><text x="8.25" y="3.9">{(w.shift > 0 ? '+' : '−') + Math.abs(w.shift).toFixed(2)} pt</text></g>)}
        <g className="ruler"><line x1="0" x2={width} y1="39" y2="39" />
          {Array.from({ length: end + 1 }, (_, i) => <line key={i} x1={i * MM} x2={i * MM} y1="39" y2={i % 10 ? i % 5 ? 40.2 : 41 : 42} />)}
          {Array.from({ length: Math.floor(end / 10) + 1 }, (_, i) => <text key={i} x={i * 10 * MM} y="45.8" textAnchor={i ? 'middle' : 'start'}>{i * 10}{i ? '' : ' mm'}</text>)}</g>
      </svg></div></div>
    <figcaption>Shifts drawn {times} times larger. 1 pt is about a third of a millimetre.</figcaption>
  </figure>
}
