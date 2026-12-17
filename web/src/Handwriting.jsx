import React, { useEffect, useRef, useState } from 'react'
import FilePick from './FilePick.jsx'
import { call, form } from './api.js'

export default function Handwriting({ value, change, onRead, onBusy, multiple }) {
  const [files, setFiles] = useState([]), [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState(''), [error, setError] = useState('')
  const sequence = useRef(0)
  useEffect(() => () => { sequence.current++ }, [])
  async function read(items) {
    const id = ++sequence.current
    setFiles(items); change(''); setNotice(''); setError('')
    setBusy(!!items.length); onBusy(!!items.length)
    if (!items.length) return
    try {
      // Pages are read one at a time, in the order chosen, and joined into one transcript.
      const lines = []
      for (const item of items) {
        const page = await call('/api/handwriting', { method: 'POST', body: form({ photo: item }) })
        if (sequence.current !== id) return
        lines.push(...page.lines)
      }
      const text = lines.map(line => line.text).join('\n')
      const uncertain = lines.flatMap((line, i) => line.uncertain ? [i + 1] : [])
      change(text)
      setNotice(!text ? 'No lines found. Try a closer photo or type the wording below.'
        : uncertain.length ? 'Check these uncertain lines carefully · ' + uncertain.join(', ')
        : 'Check every instruction word against the photo. Correct any reading errors below.')
      if (text && onRead) await onRead(text)
    } catch (e) { if (sequence.current === id) setError(e.message) }
    finally { if (sequence.current === id) { setBusy(false); onBusy(false) } }
  }
  return <>
    <FilePick label={multiple ? 'Handwritten pages' : 'Handwritten page'} multiple={multiple} hint="Use dark ink, clear English handwriting and an upright photo. Leave space between lines. The reader runs locally."
      images files={files} onFiles={read} accept="image/png,image/jpeg" />
    {busy && <p role="status">Reading {files.length > 1 ? 'these pages' : 'this page'} locally · up to 20 seconds a page…</p>}
    {error && <p role="alert" className="err">{error}</p>}
    <div className="fragment">
      <label htmlFor="handText">Check the transcript</label>
      <textarea id="handText" disabled={busy} rows={value ? 9 : 4} maxLength={16000} value={value}
        placeholder="Upload a photo above or transcribe the questions here." onChange={e => change(e.target.value)} />
      <span className="hint" role="status">{notice || 'Only the wording is used. Spacing is lost when someone writes a copy by hand.'}</span>
    </div>
  </>
}
