import React, { useState, useRef, useId, useEffect } from 'react'

export const Tick = () => <svg className="tick" viewBox="0 0 16 16" aria-hidden="true"><path d="M3 8.5l3.4 3.4L13 5" fill="none" stroke="currentColor" strokeWidth="2.2" /></svg>

/* A list with a search box, for choices too many to scan. */
export default function Picker({ label, value, options, onChange }) {
  const [open, setOpen] = useState(false), [find, setFind] = useState(''), [at, setAt] = useState(0), box = useRef(null), button = useRef(null), id = useId()
  const shown = options.filter(o => o[1].toLowerCase().includes(find.trim().toLowerCase())), now = options.find(o => o[0] === value)
  useEffect(() => {
    if (!open) return
    const away = e => { if (!box.current.contains(e.target)) setOpen(false) }
    document.addEventListener('pointerdown', away); return () => document.removeEventListener('pointerdown', away)
  }, [open])
  useEffect(() => { if (open) document.getElementById(id + at)?.scrollIntoView({ block: 'nearest' }) }, [open, at])
  const show = () => { setFind(''); setAt(Math.max(0, options.indexOf(now))); setOpen(!open) }
  const choose = o => { if (o) { onChange(o[0]); setOpen(false); button.current.focus() } }
  function key(e) {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); if (shown.length) setAt((at + (e.key === 'ArrowDown' ? 1 : -1) + shown.length) % shown.length) }
    else if (e.key === 'Enter') { e.preventDefault(); choose(shown[at]) }
    else if (e.key === 'Escape') { setOpen(false); button.current.focus() }
    else if (e.key === 'Tab') setOpen(false)
  }
  return <div className="picker" ref={box}>
    <span className="label" id={id + 'l'}>{label}</span>
    <button type="button" ref={button} className="select" aria-haspopup="listbox" aria-expanded={open} aria-labelledby={id + 'l ' + id + 'v'} onClick={show}><span id={id + 'v'}>{now[1]}</span></button>
    {open && <div className="pop">
      <input type="text" role="combobox" aria-expanded="true" aria-controls={id + 'o'} aria-activedescendant={shown[at] && id + at} aria-label={'Search: ' + label} placeholder="Search" autoFocus
        value={find} onChange={e => { setFind(e.target.value); setAt(0) }} onKeyDown={key} />
      <ul role="listbox" id={id + 'o'} aria-labelledby={id + 'l'}>{shown.map((o, i) => <li key={o[0]} id={id + i} role="option" aria-selected={o === now} className={i === at ? 'at' : ''}
        onPointerMove={() => setAt(i)} onClick={() => choose(o)}><i style={{ background: o[2] }}><i style={{ background: o[4] }} /></i>{o[1]}{o === now && <Tick />}</li>)}
        {!shown.length && <li className="empty" role="presentation">Nothing matches “{find}”.</li>}</ul>
    </div>}
  </div>
}
