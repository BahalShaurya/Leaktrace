import React, { useState } from 'react'
import Picker from './Picker.jsx'
import { LIGHT, DARK, ACCENTS, SIZES, load, save, vars, isDark } from './themes.js'

function Preview({ theme, accent }) {
  return <div className="preview" style={vars(theme, accent)} aria-hidden="true">
    <div><b>Match found</b><strong>Hubballi</strong></div><p>Name two <mark>+0.30 pt</mark> sources of clean energy.</p><span className="go">Download report</span><small>Past results</small></div>
}

export default function Settings() {
  const [s, setS] = useState(load), set = o => setS(save({ ...s, ...o }))
  const own = s.accent && !ACCENTS.some(a => a[0] === s.accent), theme = (isDark(s) ? DARK : LIGHT).find(t => t[0] === s[isDark(s) ? 'dark' : 'light'])
  return <div className="wrap page"><h1>Settings</h1>
    <p className="lead">How LeakTrace looks on this computer. Changes are saved as you make them.</p>
    <section className="part"><h2>Mode</h2><div>
      <div className="segments" role="radiogroup" aria-label="Mode">{[['system', 'Same as system'], ['light', 'Light'], ['dark', 'Dark']].map(([v, n]) =>
        <label key={v}><input type="radio" name="theme-mode" checked={s.mode === v} onChange={() => set({ mode: v })} /><span>{n}</span></label>)}</div></div></section>
    <section className="part"><h2>Themes</h2><div className="two">
      <div><Picker label="Light theme" value={s.light} options={LIGHT} onChange={light => set({ light })} /><Preview theme={LIGHT.find(t => t[0] === s.light)} accent={s.accent} /></div>
      <div><Picker label="Dark theme" value={s.dark} options={DARK} onChange={dark => set({ dark })} /><Preview theme={DARK.find(t => t[0] === s.dark)} accent={s.accent} /></div></div></section>
    <section className="part"><h2>Accent colour</h2><div>
      <div className="swatches" role="radiogroup" aria-label="Accent colour">{ACCENTS.map(([v, n]) => <label key={n}><input type="radio" name="accent" checked={s.accent === v} onChange={() => set({ accent: v })} /><i style={{ background: v || theme[4] }} />{n}</label>)}
        <label className="own"><input type="color" aria-label="Your own accent colour" value={own ? s.accent : '#0077b6'} onChange={e => set({ accent: e.target.value })} />Your own{own && ' (in use)'}</label></div>
      <p className="hint">The colour is adjusted slightly when text in it would be hard to read.</p></div></section>
    <section className="part"><h2>Text</h2><div className="two">
      <div className="field"><label htmlFor="font">Font</label><input id="font" type="text" maxLength={60} placeholder="e.g. Verdana" value={s.font} onChange={e => set({ font: e.target.value })} aria-describedby="fonth" /><span className="hint" id="fonth">Any font installed on this computer. Leave it empty for the LeakTrace font.</span></div>
      <div className="field"><label htmlFor="size">Text size</label><select id="size" value={s.size} onChange={e => set({ size: +e.target.value })}>{SIZES.map(n => <option key={n} value={n}>{n} px</option>)}</select></div></div></section>
    <button type="button" className="quiet" onClick={() => setS(save({}))}>Reset to the original look</button>
  </div>
}
