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
  const selected = report.pairs.filter(p => !excluded.includes(p.question))
  const total = pairs => pairs.reduce((sum, p) => sum + p.slots, 0)
  const count = total(selected)
  const warnings = selected.filter(p => p.assessments.some(a => a.reasons.length))
  const enough = count >= report.minimum
  return <section className="review">
    <h3 aria-live="polite">{count} choices across {selected.length} questions</h3>
    <p>At least {report.minimum} intact choices are needed for {report.centres} centres. Short excerpts may be inconclusive.</p>
    <ul className="coverage" aria-label="Wording coverage by page">
      {Array.from({ length: report.pages }, (_, i) => {
        const n = total(selected.filter(p => p.page === i + 1))
        return <li key={i}><b>Page {i + 1}</b> · {n} choices
          <span className="hint">{n >= report.minimum ? 'Meets minimum' : 'Needs more text'}</span></li>
      })}
    </ul>
    <p className="hint">These are best-case counts for wording alone. A photograph may still have usable spacing.</p>
    {report.skipped && <>
      <p>Two choices give four possible versions. Clear a checkbox to keep the original for every centre.</p>
      <p className="hint">Local checks compare task words, quantities, conditions and reading load. Verify the answer key and actual difficulty yourself.</p>
      {report.skipped.length > 0 && <details><summary>{report.skipped.length} questions left unchanged automatically</summary>
        {report.skipped.map(q => <small key={q.question}>Q{q.question} · {q.reason}</small>)}
      </details>}
    </>}
    {warnings.length > 0 && <p role="alert">Check changes in {warnings.map(p => 'Q' + p.question).join(', ')} before approving.</p>}
    {!enough && <p role="alert">Too few usable choices. Include more eligible questions or select spacing only.</p>}
    {report.choices > 0 && <div className="pairs" tabIndex={0} aria-label="Wording pairs">
      {report.pairs.map(pair => <div key={pair.question}>
        <strong>Q{pair.question}
          {report.skipped && <input type="checkbox" aria-label={'Include question ' + pair.question}
            checked={!excluded.includes(pair.question)} onChange={() => toggle(pair.question)} />}
        </strong>
        <span><small>Original · {pair.slots === 2 ? "2 choices" : "1 choice"}</small><Reading text={pair.original} other={pair.alternative}/></span>
        {[pair.alternative, ...(pair.extra || [])].map((text, i) => {
          const check = pair.assessments[i]
          const label = pair.extra ? ['Edit A', 'Edit B', 'Both edits'][i] : 'Alternative'
          const delta = check.word_delta
          return <span className="variant" key={i}>
            <small>{label}{excluded.includes(pair.question) && ' · Excluded'}</small>
            <Reading text={text} other={i === 2 ? pair.alternative : pair.original} />
            <small className={check.reasons.length ? 'attention' : ''}>
              {check.reasons.join(' · ') || 'Similar demand'} · {delta === 0 ? 'Same word count' :
                (delta > 0 ? '+' : '') + delta + (Math.abs(delta) === 1 ? ' word' : ' words')}
            </small>
          </span>
        })}
      </div>)}
    </div>}
    {enough && <label className="check"><input type="checkbox" checked={approved} onChange={onChange} />
      I reviewed the selected versions for equivalent meaning, difficulty, marks and answers.</label>}
  </section>
}
