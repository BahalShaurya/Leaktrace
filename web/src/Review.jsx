import React from 'react'

function Reading({ text, other }) {
  const words = text.split(/\s+/)
  const compare = other.split(/\s+/)
  const limit = Math.min(words.length, compare.length)
  let start = 0, end = 0
  while (start < limit && words[start] === compare[start]) start++
  while (end < limit - start && words.at(-end - 1) === compare.at(-end - 1)) end++
  const change = words.slice(start, words.length - end).join(' ')
  return <>{words.slice(0, start).join(' ')} {change && <mark>{change}</mark>} {words.slice(words.length - end).join(' ')}</>
}

export default function Review({ report, approved, onChange, excluded, toggle }) {
  const count = report.choices - excluded.length
  const enough = count >= report.minimum
  return <section className="review">
    <h3 aria-live="polite">{count} wording pairs · {report.pages} pages</h3>
    <p>At least {report.minimum} intact choices are needed for {report.centres} centres. Short excerpts may be inconclusive.</p>
    <ul className="coverage" aria-label="Wording coverage by page">
      {Array.from({ length: report.pages }, (_, i) => {
        const n = report.pairs.filter(p => p.page === i + 1 && !excluded.includes(p.question)).length
        return <li key={i}><b>Page {i + 1}</b> · {n} pairs
          <span className="hint">{n >= report.minimum ? 'Meets minimum' : 'Needs more text'}</span></li>
      })}
    </ul>
    <p className="hint">These are best-case counts for wording alone. A photograph may still have usable spacing.</p>
    {report.skipped && <>
      <p>Clear a checkbox to keep that question unchanged for every centre. Check each suggestion for equal meaning and difficulty.</p>
      {report.skipped.length > 0 && <details><summary>{report.skipped.length} questions left unchanged automatically</summary>
        {report.skipped.map(q => <small key={q.question}>Q{q.question} · {q.reason}</small>)}
      </details>}
    </>}
    {!enough && <p role="alert">Too few usable pairs. Include more eligible questions or select spacing only.</p>}
    {report.choices > 0 && <div className="pairs" tabIndex={0} aria-label="Wording pairs">
      {report.pairs.map(pair => <div key={pair.question}>
        <strong>Q{pair.question}
          {report.skipped && <input type="checkbox" aria-label={'Include question ' + pair.question}
            checked={!excluded.includes(pair.question)} onChange={() => toggle(pair.question)} />}
        </strong>
        <span><small>Original</small><Reading text={pair.original} other={pair.alternative}/></span>
        <span><small>{excluded.includes(pair.question) ? 'Excluded' : 'Alternative'}</small><Reading text={pair.alternative} other={pair.original}/></span>
      </div>)}
    </div>}
    {enough && <label className="check"><input type="checkbox" checked={approved} onChange={onChange} />
      I reviewed the selected pairs for equivalent meaning, difficulty, marks and answers.</label>}
  </section>
}
