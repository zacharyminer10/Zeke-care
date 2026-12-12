/* EZAide calendar relay (Cloudflare Worker), served at https://cal.ezaide.app/
 *
 * Why it exists: a web app on the iPad isn't allowed to read a calendar link from Google or iCloud directly
 * (those sites don't allow it). This relay fetches the calendar and hands it straight back to the app.
 *
 * What it keeps: nothing. No storage, no database, no console logging. The calendar link arrives in the
 * request body (not in the web address), so it doesn't appear in request records either.
 * Keep "Workers Logs" / observability OFF for this Worker in the Cloudflare dashboard.
 *
 * Limits, so it can't be used as a general proxy: only POST from the app's own addresses, only https calendar
 * links from Google, iCloud and Outlook, only iCalendar files, at most 3 MB.
 *
 * Deploy: see relay/README.md. Tests: node tests/ical_relay_test.mjs
 */
const ORIGINS = ['https://zacharyminer10.github.io', 'https://ezaide.app', 'https://www.ezaide.app', 'capacitor://localhost', 'ionic://localhost'];
const HOSTS = [/^calendar\.google\.com$/, /^([a-z0-9-]+\.)*icloud\.com$/, /^outlook\.office365\.com$/, /^outlook\.live\.com$/, /^outlook\.office\.com$/];
const MAX = 3 * 1024 * 1024;

function cors(origin) {
  const h = { 'Vary': 'Origin', 'Cache-Control': 'no-store' };
  if (ORIGINS.includes(origin)) { h['Access-Control-Allow-Origin'] = origin; h['Access-Control-Allow-Methods'] = 'POST, OPTIONS'; h['Access-Control-Allow-Headers'] = 'Content-Type'; h['Access-Control-Max-Age'] = '86400'; }
  return h;
}
function reply(status, text, origin, type) {
  return new Response(text, { status, headers: Object.assign({ 'Content-Type': type || 'text/plain; charset=utf-8' }, cors(origin)) });
}
function allowedHost(u) { return HOSTS.some(r => r.test(u.hostname)); }
async function readCapped(res, max) {
  if (!res.body) return '';
  const reader = res.body.getReader(), parts = [];
  let size = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    size += value.byteLength;
    if (size > max) { try { await reader.cancel(); } catch (e) {} return null; }
    parts.push(value);
  }
  const all = new Uint8Array(size);
  let o = 0;
  for (const p of parts) { all.set(p, o); o += p.byteLength; }
  return new TextDecoder('utf-8').decode(all);
}

export default {
  async fetch(req) {
    const origin = req.headers.get('Origin') || '';
    if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: cors(origin) });
    if (req.method !== 'POST') return reply(405, 'Use POST.', origin);
    if (!ORIGINS.includes(origin)) return reply(403, 'This relay only works for the EZAide app.', origin);
    let raw = (await req.text()).trim();
    if (raw.length > 2000) return reply(400, 'That link is too long to be a calendar link.', origin);
    raw = raw.replace(/^webcals?:\/\//i, 'https://');
    let u;
    try { u = new URL(raw); } catch (e) { return reply(400, 'That isn’t a web link. Copy the whole calendar link and try again.', origin); }
    if (u.protocol !== 'https:' || u.username || u.password || u.port) return reply(400, 'The calendar link should start with https:// or webcal://.', origin);
    if (!allowedHost(u)) return reply(400, 'EZAide can read Google Calendar, iCloud and Outlook calendar links. This link is from another service.', origin);
    // Redirects are followed by hand (at most 3), and every hop must again be https on an allowed host,
    // so an open redirect on one of those sites can't send the relay anywhere else.
    let up, at = u;
    for (let hop = 0; ; hop++) {
      try {
        up = await fetch(at.toString(), { redirect: 'manual', headers: { 'Accept': 'text/calendar, text/plain;q=0.8' }, cf: { cacheTtl: 0, cacheEverything: false } });
      } catch (e) { return reply(502, 'The calendar service didn’t answer. Try again later.', origin); }
      if (![301, 302, 303, 307, 308].includes(up.status)) break;
      const loc = up.headers.get('Location');
      let next = null;
      try { next = new URL(loc, at); } catch (e) {}
      if (hop >= 3 || !next || next.protocol !== 'https:' || next.username || next.password || next.port || !allowedHost(next)) return reply(502, 'The calendar link sent us somewhere unexpected.', origin);
      at = next;
    }
    if (up.status === 404 || up.status === 410) return reply(404, 'The calendar service says this link doesn’t exist (it may have been reset). Copy the link again.', origin);
    if (up.status === 401 || up.status === 403) return reply(403, 'The calendar service won’t share this calendar. Check it’s the secret or public iCal link.', origin);
    if (!up.ok) return reply(502, 'The calendar service had a problem (' + up.status + '). Try again later.', origin);
    const len = +(up.headers.get('Content-Length') || 0);
    if (len > MAX) return reply(413, 'That calendar is too big (over 3 MB). Use a calendar just for appointments.', origin);
    // Read at most 3 MB (counted in bytes, as it arrives), even when the service doesn't say the size up front.
    const body = await readCapped(up, MAX);
    if (body === null) return reply(413, 'That calendar is too big (over 3 MB). Use a calendar just for appointments.', origin);
    if (!/^\s*BEGIN:VCALENDAR/i.test(body)) return reply(422, 'That link didn’t return a calendar. Copy the iCal link (it usually ends in .ics).', origin);
    return reply(200, body, origin, 'text/calendar; charset=utf-8');
  }
};
