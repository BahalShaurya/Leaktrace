/* A theme is a paper colour, an ink and an accent. Everything else is mixed from them, and readable() keeps
   text at 4.5:1 or better, so any theme works with any accent. Check: node src/themes.test.mjs */
export const LIGHT = [
  ['proof', 'LeakTrace Light', '#ffffff', '#101418', '#0077b6'], ['github', 'GitHub Light', '#ffffff', '#1f2328', '#0969da'],
  ['vscode', 'VS Code Light', '#ffffff', '#3b3b3b', '#005fb8'], ['one', 'One Light', '#fafafa', '#383a42', '#4078f2'],
  ['latte', 'Catppuccin Latte', '#eff1f5', '#4c4f69', '#8839ef'], ['dawn', 'Rosé Pine Dawn', '#faf4ed', '#464261', '#286983'],
  ['solarized', 'Solarized Light', '#fdf6e3', '#073642', '#268bd2'], ['gruvbox', 'Gruvbox Light', '#fbf1c7', '#3c3836', '#076678'],
  ['snow', 'Nord Light', '#eceff4', '#2e3440', '#5e81ac'], ['contrast', 'High Contrast Light', '#ffffff', '#000000', '#0000c8']]
export const DARK = [
  ['proof', 'LeakTrace Dark', '#0d1318', '#e9eff4', '#4fb3e8'], ['github', 'GitHub Dark', '#0d1117', '#e6edf3', '#4493f8'],
  ['dimmed', 'GitHub Dark Dimmed', '#22272e', '#cdd9e5', '#539bf5'], ['vscode', 'VS Code Dark', '#1f1f1f', '#d4d4d4', '#3794ff'],
  ['one', 'One Dark Pro', '#282c34', '#d7dae0', '#61afef'], ['dracula', 'Dracula', '#282a36', '#f8f8f2', '#bd93f9'],
  ['mocha', 'Catppuccin Mocha', '#1e1e2e', '#cdd6f4', '#cba6f7'], ['nord', 'Nord', '#2e3440', '#eceff4', '#88c0d0'],
  ['tokyo', 'Tokyo Night', '#1a1b26', '#c0caf5', '#7aa2f7'], ['rose', 'Rosé Pine', '#191724', '#e0def4', '#c4a7e7'],
  ['solarized', 'Solarized Dark', '#002b36', '#eee8d5', '#2aa198'], ['gruvbox', 'Gruvbox Dark', '#282828', '#ebdbb2', '#fabd2f'],
  ['monokai', 'Monokai', '#272822', '#f8f8f2', '#a6e22e'], ['contrast', 'High Contrast Dark', '#000000', '#ffffff', '#ffd60a']]
export const ACCENTS = [['', 'Theme colour'], ['#0077b6', 'Blue'], ['#0f8b8d', 'Teal'], ['#2e8b57', 'Green'], ['#c77700', 'Amber'], ['#d1382c', 'Red'], ['#c2307a', 'Pink'], ['#7a4fd0', 'Violet'], ['#5c6773', 'Grey']]
export const SIZES = [14, 15, 16, 17, 18, 20, 22]

const rgb = c => [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16))
export const mix = (a, b, t) => { const B = rgb(b); return '#' + rgb(a).map((v, i) => Math.round(v + (B[i] - v) * t).toString(16).padStart(2, '0')).join('') }
const light = c => { const [r, g, b] = rgb(c).map(v => (v /= 255) <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4); return .2126 * r + .7152 * g + .0722 * b }
export const contrast = (a, b) => { const [x, y] = [light(a), light(b)].sort((p, q) => q - p); return (x + .05) / (y + .05) }
function readable(color, ink, grounds, least = 4.5) {
  for (let t = 0; t < 1; t += .04) { const c = mix(color, ink, t); if (grounds.every(g => contrast(c, g) >= least)) return c }
  return ink
}
export function tokens([, , bg, ink, own], accent) {
  const raw = accent || own, tint = mix(bg, raw, .1), on = [bg, tint], acc = readable(raw, ink, on)
  return { bg, ink, tint, acc, 'acc-ink': contrast(acc, '#ffffff') >= contrast(acc, '#000000') ? '#ffffff' : '#000000', mut: readable(mix(ink, bg, .35), ink, on),
    line: mix(bg, acc, .34), edge: readable(mix(ink, bg, .5), ink, on, 3), warn: readable('#b86200', ink, on), bad: readable('#d1382c', ink, on) }
}

/* Saved in a cookie, not localStorage: the desktop app starts on a new port each time, and cookies are shared between ports. */
const START = { mode: 'system', light: 'proof', dark: 'proof', accent: '', font: '', size: 16 }
export function clean(o) {
  const has = (list, id) => list.some(t => t[0] === id)
  const s = { ...START, ...(o && typeof o === 'object' ? o : {}) }
  return { mode: ['light', 'dark'].includes(s.mode) ? s.mode : 'system', light: has(LIGHT, s.light) ? s.light : 'proof', dark: has(DARK, s.dark) ? s.dark : 'proof',
    accent: /^#[0-9a-f]{6}$/i.test(s.accent) ? s.accent : '', font: String(s.font).replace(/["\\;{}<>\n]/g, '').slice(0, 60), size: SIZES.includes(s.size) ? s.size : 16 }
}
export function load() {
  try { return clean(JSON.parse(decodeURIComponent(/(?:^|; )appearance=([^;]*)/.exec(document.cookie)[1]))) } catch { return clean() }
}
export const isDark = s => s.mode === 'dark' || (s.mode === 'system' && matchMedia('(prefers-color-scheme: dark)').matches)
export const pick = (s, dark = isDark(s)) => (dark ? DARK : LIGHT).find(t => t[0] === s[dark ? 'dark' : 'light'])
export const vars = (theme, accent) => Object.fromEntries(Object.entries(tokens(theme, accent)).map(([k, v]) => ['--' + k, v]))
export function apply(s) {
  const root = document.documentElement, dark = isDark(s)
  for (const [k, v] of Object.entries(vars(pick(s, dark), s.accent))) root.style.setProperty(k, v)
  root.dataset.theme = root.style.colorScheme = dark ? 'dark' : 'light'
  root.style.fontSize = s.size / 16 * 100 + '%'
  root.style.setProperty('--font', (s.font ? `"${s.font}", ` : '') + '"Hanken Grotesk Variable", "Segoe UI", system-ui, sans-serif')
}
export function save(s) {
  s = clean(s); apply(s)
  document.cookie = 'appearance=' + encodeURIComponent(JSON.stringify(s)) + '; path=/; max-age=31536000; samesite=strict'
  window.dispatchEvent(new CustomEvent('appearance', { detail: s }))
  return s
}
