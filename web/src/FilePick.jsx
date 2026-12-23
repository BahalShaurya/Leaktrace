import React, { useState, useEffect, useId } from 'react'

/* A drop area around a real file input, so keyboard and screen-reader users get the normal control. */
export default function FilePick({ label, hint, accept, multiple, files, onFiles, images, rotations, onRotate }) {
  const [over, setOver] = useState(false), id = useId(), [urls, setUrls] = useState([])
  useEffect(() => {
    if (!images) return
    const u = files.map(f => URL.createObjectURL(f)); setUrls(u); return () => u.forEach(URL.revokeObjectURL)
  }, [files, images])
  const add = list => { const l = [...list]; if (l.length) onFiles(multiple ? [...files, ...l.filter(f => !files.some(g => g.name === f.name && g.size === f.size))].slice(0, 10) : l.slice(0, 1)) }
  return (<div className="field">
    <label htmlFor={id}>{label}</label>
    <div className={'drop' + (over ? ' over' : '')} onDragOver={e => { e.preventDefault(); setOver(true) }} onDragLeave={() => setOver(false)} onDrop={e => { e.preventDefault(); setOver(false); add(e.dataTransfer.files) }}>
      <input id={id} type="file" accept={accept} multiple={multiple} aria-describedby={id + 'h'} onChange={e => { add(e.target.files); e.target.value = '' }} /> <span className="or" aria-hidden="true">or drop {multiple ? 'files' : 'a file'} here</span>
      <span className="hint" id={id + 'h'}>{hint}</span>
    </div>
    {files.length > 0 && <ul className={images ? (onRotate ? 'thumbs rotate-pages' : 'thumbs') : 'picked'}>{files.map((f, i) => <li key={f.name + f.size}>
      {images && urls[i] && <img src={urls[i]} alt={onRotate ? 'Page ' + (i + 1) : ''}
        style={onRotate ? { transform: 'rotate(' + (rotations[i] || 0) + 'deg)' } : undefined} />}<span className="fname">{f.name}</span>
      {onRotate && <div className="inline">
        <button type="button" className="link" aria-label={`Rotate page ${i+1} left and read again`} onClick={() => onRotate(i, -90)}>↶ Left</button>
        <button type="button" className="link" aria-label={`Rotate page ${i+1} right and read again`} onClick={() => onRotate(i, 90)}>↷ Right</button>
      </div>}
      <button type="button" className="link" aria-label={`Remove ${f.name}`} onClick={() => onFiles(files.filter(g => g !== f))}>Remove</button></li>)}</ul>}
  </div>)
}
