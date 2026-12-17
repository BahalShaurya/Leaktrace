import React, { useEffect, useRef, useState } from 'react'
import FilePick from './FilePick.jsx'
import { call, form } from './api.js'

export default function Handwriting({ value, change, onRead, onBusy }) {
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
      const { lines } = await call('/api/handwriting', { method: 'POST', body: form({ photo: items[0] }) })
      if (sequence.current !== id) return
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
    <FilePick label="Handwritten page" hint="Use dark ink, clear English handwriting and an upright photo. Leave space between lines. The reader runs locally."
      images files={files} onFiles={read} accept="image/png,image/jpeg" />
    {busy && <p role="status">Reading this page locally…</p>}
    {error && <p role="alert" className="err">{error}</p>}
    <div className="fragment">
      <label htmlFor="handText">Check the transcript</label>
      <textarea id="handText" disabled={busy} rows={value ? 9 : 4} maxLength={16000} value={value}
        placeholder="Upload a photo above or transcribe the questions here." onChange={e => change(e.target.value)} />
      <span className="hint" role="status">{notice || 'Only the wording is used. Spacing is lost when someone writes a copy by hand.'}</span>
    </div>
  </>
}
