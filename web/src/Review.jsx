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

function Order({ order, centres, most }) {
  const parts = order.sections.filter(s => s.name)
  return <>
    <h3>Question order</h3>
    <p>Every centre gets the {order.questions} questions in its own order{parts.length > 0 && ', inside ' + parts.map(s => `${s.name} (${s.size})`).join(' and ')}.
      A leaked text needs about {order.needed} questions still in order to name a centre.</p>
    {most < centres && <p role="alert">This paper allows too few orders for {centres} centres (enough for {most}).
      {parts.length > 0 ? ' Delete the part names from the questions to shuffle the whole paper, or turn the question order off.' : ' Turn the question order off.'}</p>}
    {order.refers.length > 0 && <p role="alert">Check {order.refers.map(i => 'Q' + i).join(', ')}: the text seems to refer to another question, and shuffling would separate them.</p>}
  </>
}

export default function Review({ report, approved, onChange, excluded, toggle, few, orders, blocked, shuffle }) {
  const order = shuffle && report.order && <Order order={report.order} centres={report.centres} most={orders} />
  const marking = 'These questions can be answered in any order, and I will mark each centre with its own answer order.'
  if (!report.pairs) return <section className="review">{order}
    {!blocked && <label className="check"><input type="checkbox" checked={approved} onChange={onChange} /> {marking}</label>}</section>
  // Hopelessly few choices on a short paper: do not make anyone read wording that will not be used.
  if (few && shuffle && report.pairs.reduce((n, p) => n + p.slots, 0) < report.minimum) return <section className="review">
    <p>This paper has too few questions that can be reworded safely, so every copy keeps the original wording. The question order marks the copies instead.</p>
    {order}{!blocked && <label className="check"><input type="checkbox" checked={approved} onChange={onChange} /> {marking}</label>}</section>
  const selected = report.pairs.filter(p => !excluded.includes(p.question))
  const total = pairs => pairs.reduce((sum, p) => sum + p.slots, 0)
  const count = total(selected)
  const warnings = selected.filter(p => p.assessments.some(a => a.reasons.length))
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
    {few && <p role="alert">Too few usable wording choices for this paper. {shuffle ? 'All copies will keep the original wording, and the question order is used instead.'
      : 'Include more eligible questions, turn on the question order, or select spacing only.'}</p>}
    {order}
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
    {!blocked && <label className="check"><input type="checkbox" checked={approved} onChange={onChange} />
      {!few && 'I reviewed the selected versions for equivalent meaning, difficulty, marks and answers. '}{shuffle && marking}</label>}
  </section>
}
