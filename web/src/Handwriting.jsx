import React, { useEffect, useRef, useState } from 'react'
import FilePick from './FilePick.jsx'
import { call, form } from './api.js'

export default function Handwriting({ value, change, onRead, onBusy, multiple, caseId, examKey, onReview }) {
  const [files, setFiles] = useState([]), [busy, setBusy] = useState(false)
  const [usePaper, setUsePaper] = useState(true), [comparison, setComparison] = useState(null)
  const [checked, setChecked] = useState(false)
  const [notice, setNotice] = useState(''), [error, setError] = useState('')
  const sequence = useRef(0)
  useEffect(() => () => { sequence.current++ }, [])
  async function read(items) {
    const id = ++sequence.current
    setFiles(items); change(''); setNotice(''); setError('')
    setComparison(null); setChecked(false); onReview?.(false)
    setBusy(!!items.length); onBusy(!!items.length)
    if (!items.length) return
    try {
      // Pages are read one at a time, in the order chosen, and joined into one transcript.
      const lines = [], original = []
      const context = usePaper && caseId && examKey ? { case_id: caseId, key: examKey } : {}
      let guided = false
      for (const item of items) {
        const page = await call('/api/handwriting', { method: 'POST', body: form({ photo: item, ...context }) })
        if (sequence.current !== id) return
        lines.push(...page.lines)
        original.push(...(page.raw_lines || page.lines))
        guided ||= page.guided
      }
      const text = lines.map(line => line.text).join('\n')
      const uncertain = lines.flatMap((line, i) => line.uncertain ? [i + 1] : [])
      change(text)
      const changed = lines.flatMap((line, i) => original[i].text !== line.text ? [i] : [])
      if (guided && changed.length) {
        setComparison({ original, lines, changed })
        onReview?.(true)
      }
      setNotice(!text ? 'No lines found. Try a closer photo or type the wording below.'
        : uncertain.length ? 'Check these uncertain lines carefully · ' + uncertain.join(', ')
        : 'Check every instruction word against the photo. Correct any reading errors below.')
      if (text && caseId) setNotice(n => (guided ? 'Exam guidance applied. ' : 'Plain OCR used. ') + n)
      if (text && onRead) await onRead(text)
    } catch (e) { if (sequence.current === id) setError(e.message) }
    finally { if (sequence.current === id) { setBusy(false); onBusy(false) } }
  }
  return <>
    {caseId && <label className="choice"><input type="checkbox" checked={usePaper} disabled={busy}
      onChange={e => setUsePaper(e.target.checked)} />
      Use the original exam to check handwriting. Enter the key before uploading an archived English exam.</label>}
    <FilePick label={multiple ? 'Handwritten pages' : 'Handwritten page'} multiple={multiple} hint="Use dark ink, clear English handwriting and an upright photo. Leave space between lines. The reader runs locally."
      images files={files} onFiles={read} accept="image/png,image/jpeg" />
    {busy && <p role="status">Reading {files.length > 1 ? 'these pages' : 'this page'} locally…</p>}
    {error && <p role="alert" className="err">{error}</p>}
    {caseId && !busy && files.length > 0 && <button type="button" className="quiet" onClick={() => read(files)}>
      {value ? 'Read again and replace transcript' : 'Read again'}
    </button>}
    {comparison && <details open>
      <summary>Review changes on {comparison.changed.length} line{comparison.changed.length === 1 ? '' : 's'}</summary>
      {comparison.changed.map(i => <p key={i}><strong>Line {i + 1} · OCR</strong> {comparison.original[i].text}<br />
        <strong>Suggested</strong> {comparison.lines[i].text}</p>)}
      <button type="button" onClick={() => {
        change(comparison.original.map(line => line.text).join('\n'))
        setComparison(null); onReview?.(false); setNotice('Original OCR restored. Check the text against the photo.')
      }}>Restore original OCR and discard edits</button>
    </details>}
    <div className="fragment">
      <label htmlFor="handText">Check the transcript</label>
      <textarea id="handText" disabled={busy} rows={value ? 9 : 4} maxLength={16000} value={value}
        placeholder="Upload a photo above or transcribe the questions here." onChange={e => {
          change(e.target.value)
          if (comparison) { setChecked(false); onReview?.(true) }
        }} />
      <span className="hint" role="status">{notice || 'Only the wording is used. Spacing is lost when someone writes a copy by hand.'}</span>
    </div>
    {comparison && <label className="choice"><input type="checkbox" checked={checked}
      onChange={e => { setChecked(e.target.checked); onReview?.(!e.target.checked) }} />
      I checked the transcript and instruction words against the photo.</label>}
  </>
}
