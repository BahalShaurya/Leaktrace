import React, { useState } from 'react'
import { when, plural } from './api.js'

/* Strength on a log scale: left = plain chance, right = one in a million or rarer. */
function Strength({ p, alpha }) {
  const pos = x => Math.max(0, Math.min(1, -Math.log10(Math.max(x, 1e-300)) / 6)) * 100
  return (<div className="strength" role="img" aria-label={`Chance of a false match: ${p <= 1e-6 ? 'below one in a million' : p.toPrecision(2)}. Limit: ${alpha}.`}>
    <div className="track"><div className={'fill' + (p < alpha ? ' pass' : '')} style={{ width: pos(p) + '%' }} /><i style={{ left: pos(alpha) + '%' }} /></div>
    <div className="scale"><span>Could be chance</span><span style={{ left: pos(alpha) + '%' }} className="mid">Needed</span><span>1 in a million</span></div></div>)
}

export default function Result({ r }) {
  const x = r.result, [shown, setShown] = useState(0), others = (x.candidate_centres || []).filter(c => c !== x.best_centre), ph = r.photos[shown]
  const lines = Object.entries(x.lines_by_centre || {}).filter(([, n]) => n > 0).sort((a, b) => b[1] - a[1])
  return (<article className="result" aria-live="polite">
    <section className={'verdict ' + (x.accept ? 'ok' : 'no')}>
      {x.accept ? <><p className="tag">Match found</p><h2>{x.best_centre}</h2><p>The leaked copy most probably came from this centre. The chance of a match this strong by coincidence is {x.chance_match}.</p></>
        : <><p className="tag">No centre identified</p><h2>{x.conflict ? 'These photos show different copies' : x.p_best == null ? 'The text could not be read' : r.advice?.[0]?.code === 'no_pattern' ? 'No centre’s pattern found' : 'Not enough evidence'}</h2>
          <p>{r.advice?.length ? 'Don’t draw any conclusion about a centre from this result.' : x.conflict ? `They match ${x.conflict.join(' and ')}. Check each copy’s photos separately.` : x.p_best == null ? 'Try a sharper photo, taken straight on, that shows more of the page.' : 'Don’t draw any conclusion about a centre. Adding more photos of the same copy can help. Also check that you chose the right case and key.'}</p></>}
      {x.p_best != null && !x.conflict && <Strength p={x.p_best} alpha={r.alpha} />}
      {x.accept && <p className="caution">This is a lead, not proof. It shows whose copy was photographed, not who leaked it, and it is not the probability of guilt.</p>}
    </section>
    {r.advice?.length > 0 && <section className="card"><h3>What to do next</h3><ul className="advice">{r.advice.map(a => <li key={a.code}><b>{a.title}</b>{a.photos.length > 0 && <span className="meta">{a.photos.map(n => r.photos[n - 1].name).join(', ')}</span>}<p>{a.text}</p></li>)}</ul></section>}
    {x.accept && others.length > 0 && <section className="card warnbox"><h3>More than one copy was used</h3><p>The patterns of <b>{[x.best_centre, ...others].join(', ')}</b> are all present. Someone may have combined several copies.</p>
      {lines.length > 1 && <p className="hint">Lines that fit each centre best: {lines.map(([c, n]) => `${c} ${n}`).join(', ')}.</p>}</section>}
    {x.accept && <section className="card"><h3>Closest centres</h3><table><thead><tr><th>Centre</th><th className="num">Score</th><th aria-hidden="true"></th></tr></thead><tbody>
      {x.ranking.map(([c, t]) => <tr key={c}><td>{c}</td><td className="num">{t.toFixed(2)}</td><td className="wide"><div className="bar"><div style={{ width: Math.max(0, Math.min(1, t)) * 100 + '%' }} /></div></td></tr>)}</tbody></table>
      <p className="hint">1.00 is a perfect match. The other centres should score much lower.</p></section>}
    <section className="card"><h3>{r.photos.length > 1 ? 'Photos' : 'Photo'}</h3>
      <div className="tabs2" role="group" aria-label="Choose a photo">{r.photos.map((p, i) => <button key={p.sha256} aria-pressed={i === shown} onClick={() => setShown(i)}><b>{p.name}</b>
        <span>{p.accept ? `Matches ${p.best_centre} on its own` : p.n_gaps ? 'Not enough on its own' : 'Could not be read'}</span></button>)}</div>
      {ph.overlay ? <><p className="legend"><i className="g" />Shift fits the centre <i className="r" />Doesn’t fit <i className="n" />Not a marked word</p><a href={ph.overlay} download={`leaktrace_${r.id}_${shown + 1}.jpg`}><img className="ov" src={ph.overlay} alt={`Measured word shifts drawn on ${ph.name}`} /></a></>
        : <p className="empty">LeakTrace could not line this photo up with the paper.</p>}</section>
    <section className="card"><details><summary>Technical details</summary><dl>
      <dt>Report</dt><dd>{r.id}, {when(r.created)}, by {r.by}</dd><dt>Case</dt><dd>{r.case_title} ({r.case_id}, {plural(x.n_centres || 0, 'centre')})</dd>
      {x.p_best != null && <><dt>Family-wise p</dt><dd>{x.p_best.toExponential(2)}, accepted below {r.alpha}</dd><dt>z / lead over second</dt><dd>{x.z_best?.toFixed(1)} / {x.margin_z?.toFixed(1)} σ</dd><dt>Measured</dt><dd>{x.n_gaps} word gaps and {x.n_lines} lines</dd></>}
      {r.photos.map((p, i) => <React.Fragment key={p.sha256}><dt>SHA-256, photo {i + 1}</dt><dd><code>{p.sha256}</code></dd></React.Fragment>)}</dl></details></section>
    <a className="button" href={`/api/results/${r.id}/report`}>Download report (PDF)</a>
  </article>)
}
