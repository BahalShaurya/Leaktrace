export async function call(url, opts) {
  let r
  try { r = await fetch(url, opts) } catch { throw new Error('Cannot reach LeakTrace. Check that it is still running.') }
  if (r.status === 401 && url !== '/api/login' && url !== '/api/me') window.dispatchEvent(new Event('signed-out'))
  if (!r.ok) {
    const d = (await r.json().catch(() => ({}))).detail
    throw new Error(typeof d === 'string' ? d.charAt(0).toUpperCase() + d.slice(1) : `Something went wrong (${r.status}).`)
  }
  return r.json()
}
export const form = o => { const f = new FormData(); for (const [k, v] of Object.entries(o)) (Array.isArray(v) ? v : [v]).forEach(x => f.append(k, x)); return f }
export const when = t => new Date(t * 1000).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
export const plural = (n, w) => `${n} ${w}${n === 1 ? '' : 's'}`
