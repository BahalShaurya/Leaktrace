import React, { useState } from 'react'
import { when, plural } from './api.js'

/* Strength on a log scale: left = plain chance, right = one in a million or rarer. */
function Strength({ p, alpha }) {
  const pos = x => Math.max(0, Math.min(1, -Math.log10(Math.max(x, 1e-300)) / 6)) * 100
  return (<div className="strength" role="img" aria-label={`Chance of a false match: ${p <= 1e-6 ? 'below one in a million' : p.toPrecision(2)}. Limit: ${alpha}.`}>
    <div className="track"><div className={'fill' + (p < alpha ? ' pass' : '')} style={{ width: pos(p) + '%' }} /><i style={{ left: pos(alpha) + '%' }} /></div>
    <div className="scale"><span>Could be chance</span><span style={{ left: pos(alpha) + '%' }} className="mid">Needed</span><span>1 in a million</span></div></div>)
}

/* Which questions of the exam the leaked text contains, even when rewritten. Says nothing about a centre. */
function Content({ c }) {
  const n = c.rows.length, texts = c.rows.some(x => x.leaked)
  return <section className="card"><h3>Questions from this exam</h3>
    <p><b>{n} of {c.total}</b> {n ? 'questions look like this exam’s, including rewritten ones. Compare them yourself: similar questions also appear in other papers.' : 'questions were recognised. The text may come from another paper or be rewritten beyond recognition.'}</p>
    {n > 0 && <div className="scroll"><table><thead><tr><th>Exam question</th>{texts && <th>In the leak</th>}<th>Likeness</th></tr></thead><tbody>
      {c.rows.map(x => <tr key={x.question}><td>Q{x.question}{x.original && <span className="meta">{x.original}</span>}</td>{texts && <td>{x.leaked}</td>}
        <td>{x.score >= .75 ? 'Very close' : x.score >= .5 ? 'Close' : 'Partly'}{x.changed.length > 0 && <span className="meta">Different {x.changed.join(' and ')}</span>}</td></tr>)}</tbody></table></div>}
    {!texts && n > 0 && <p className="hint">Question texts are shown only right after an analysis. They are not saved.</p>}
  </section>
}

export default function Result({ r }) {
  const x = r.result, [shown, setShown] = useState(0), others = (x.candidate_centres || []).filter(c => c !== x.best_centre), ph = r.photos[shown]
  const lines = Object.entries(x.lines_by_centre || {}).filter(([, n]) => n > 0).sort((a, b) => b[1] - a[1])
  return (<article className="result" aria-live="polite">
    <section className={'verdict ' + (x.accept ? 'ok' : 'no')}>
      {x.accept ? <><p className="tag">Match found</p><h2>{x.best_centre}</h2><p>Under the unrelated-copy model, the chance of a match this strong is {x.chance_match}.</p></>
        : x.issued_mismatch ? <><p className="tag">No centre identified</p><h2>Key check failed</h2><p>{x.reason}</p></>
        : x.evidence ? <><p className="tag">No centre identified</p><h2>{x.ambiguous ? 'Conflicting evidence' : 'Not enough evidence'}</h2><p>{x.reason}</p></>
        : <><p className="tag">No centre identified</p><h2>{x.conflict ? 'These photos show different copies' : x.p_best == null ? 'The text could not be read' : r.advice?.[0]?.code === 'no_pattern' ? 'No centre’s pattern found' : 'Not enough evidence'}</h2>
          <p>{r.advice?.length ? 'Don’t draw any conclusion about a centre from this result.' : x.conflict ? `They match ${x.conflict.join(' and ')}. Check each copy’s photos separately.` : x.p_best == null ? 'Try a sharper photo, taken straight on, that shows more of the page.' : 'Don’t draw any conclusion about a centre. Adding more photos of the same copy can help. Also check that you chose the right case and key.'}</p></>}
      {x.p_best != null && !x.conflict && <Strength p={x.p_best} alpha={r.alpha} />}
      {x.accept && <p className="caution">Treat this as an investigative lead. A match cannot prove who leaked the paper.</p>}
    </section>
    {x.evidence && <section className="card"><h3>Evidence by layer</h3>
      {Object.entries(x.evidence).map(([name, item]) => <div key={name} className="channel">
        <b>{{ wording: 'Wording', order: 'Question order' }[name] || 'Spacing'} · {item.accept ? 'Match' : 'Inconclusive'}</b>
        <span className="hint">{name === 'wording'
          ? item.observed + ' of ' + item.available + ' choices readable · ' + item.minimum + ' minimum · ' + item.contradictions + ' contradictory'
          : name === 'order' ? item.observed + ' of ' + item.available + ' questions recognised · about ' + item.minimum + ' in order needed'
          : (item.n_gaps || 0) + ' gaps · ' + (item.n_lines || 0) + ' lines'}</span>
        {item.p_best != null && <span className="hint">Adjusted p = {item.p_best.toExponential(2)} · threshold {Number(item.threshold.toPrecision(2))}</span>}
        {item.matches != null && item.matches < item.observed && <span className="hint">
          {item.observed - item.matches} choices disagree with the closest pattern. Check for transcription errors or mixed copies.
        </span>}
        {item.review && <span className="hint">{name === 'order' ? 'Less certain and out of place: ' + item.review.map(i => 'Q' + i).join(', ') + '. Compare them with the leak, in case questions were swapped.'
          : 'Review ' + item.review.map(i => 'Q' + i).join(', ') + ' against the photo.'}</span>}
        {item.mixture && <span className="hint">A combination of {item.mixture.size} copies could explain all readable choices. Check the fragments separately.</span>}
        {!item.accept && <span className="hint">{item.reason}</span>}
      </div>)}
    </section>}
    {r.content && <Content c={r.content} />}
    {r.advice?.length > 0 && <section className="card"><h3>What to do next</h3><ul className="advice">{r.advice.map(a => <li key={a.code}><b>{a.title}</b>{a.photos.length > 0 && <span className="meta">{a.photos.map(n => r.photos[n - 1].name).join(', ')}</span>}<p>{a.text}</p></li>)}</ul></section>}
    {x.accept && others.length > 0 && <section className="card warnbox"><h3>More than one copy was used</h3><p>The patterns of <b>{[x.best_centre, ...others].join(', ')}</b> are all present. Someone may have combined several copies.</p>
      {lines.length > 1 && <p className="hint">Lines that fit each centre best: {lines.map(([c, n]) => `${c} ${n}`).join(', ')}.</p>}</section>}
    {x.accept && x.ranking.length > 1 && x.channel !== 'wording' && <section className="card"><h3>Closest centres</h3><table><thead><tr><th>Centre</th><th className="num">Score</th><th aria-hidden="true"></th></tr></thead><tbody>
      {x.ranking.map(([c, t]) => <tr key={c}><td>{c}</td><td className="num">{t.toFixed(2)}</td><td className="wide"><div className="bar"><div style={{ width: Math.max(0, Math.min(1, t)) * 100 + '%' }} /></div></td></tr>)}</tbody></table>
      <p className="hint">1.00 is a perfect match. The other centres should score much lower.</p></section>}
    {ph && <section className="card"><h3>{r.photos.length > 1 ? 'Photos' : 'Photo'}</h3>
      <div className="tabs2" role="group" aria-label="Choose a photo">{r.photos.map((p, i) => <button key={p.sha256} aria-pressed={i === shown} onClick={() => setShown(i)}><b>{p.name}</b>
        <span>{p.accept ? `Matches ${p.best_centre} on its own` : p.n_gaps ? 'Not enough on its own' : 'Could not be read'}</span></button>)}</div>
      {ph.recovery && <p className="hint">{ph.recovery === 'motion' ? 'Motion correction applied · estimated blur ' + ph.motion_px + ' px'
        : ph.recovery === 'sharpen' ? 'Sharpening improved text alignment' : 'Standard photo processing'}</p>}
      {ph.overlay ? <><p className="legend"><i className="g" />Shift fits the centre <i className="r" />Doesn’t fit <i className="n" />Not a marked word</p><a href={ph.overlay} download={`leaktrace_${r.id}_${shown + 1}.jpg`}><img className="ov" src={ph.overlay} alt={`Measured word shifts drawn on ${ph.name}`} /></a></>
        : <p className="empty">No spacing overlay available for this result.</p>}</section>}
    <section className="card"><details><summary>Technical details</summary><dl>
      <dt>Report</dt><dd>{r.id}, {when(r.created)}, by {r.by}</dd><dt>Case</dt><dd>{r.case_title} ({r.case_id}, {plural(x.n_centres || 0, 'centre')})</dd>
      {x.p_best != null && <><dt>Family-wise p</dt><dd>{x.p_best.toExponential(2)}, accepted below {r.alpha}</dd>{x.z_best != null && <><dt>z / lead over second</dt><dd>{x.z_best?.toFixed(1)} / {x.margin_z?.toFixed(1)} σ</dd><dt>Measured</dt><dd>{x.n_gaps} word gaps and {x.n_lines} lines</dd></>}</>}
      {(r.transcript_sha256 || []).map((hash, i) => <React.Fragment key={i}><dt>SHA-256, fragment {i + 1}</dt><dd><code>{hash}</code></dd></React.Fragment>)}
      {r.photos.map((p, i) => <React.Fragment key={p.sha256}><dt>SHA-256, photo {i + 1}</dt><dd><code>{p.sha256}</code></dd></React.Fragment>)}</dl></details></section>
    <a className="button" href={`/api/results/${r.id}/report`}>Download report (PDF)</a>
  </article>)
}
