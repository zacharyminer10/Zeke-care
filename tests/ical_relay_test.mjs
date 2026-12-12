// Tests for relay/ical-relay.js without the network: the calendar services are faked.
// Run: node tests/ical_relay_test.mjs
import { readFileSync, writeFileSync, mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, dirname } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const dir = mkdtempSync(join(tmpdir(), 'relay-'));
const file = join(dir, 'relay.mjs');
writeFileSync(file, readFileSync(join(here, '..', 'relay', 'ical-relay.js'), 'utf8'));
const relay = (await import(pathToFileURL(file).href)).default;

const ICS = 'BEGIN:VCALENDAR\r\nVERSION:2.0\r\nBEGIN:VEVENT\r\nUID:a\r\nDTSTART:20261203T150000Z\r\nSUMMARY:Test\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n';
const seen = [];
globalThis.fetch = async (url, opt) => {
  seen.push(url);
  if (opt && opt.redirect !== 'manual') return new Response('relay must follow redirects itself', { status: 500 });
  const go = (to) => new Response('', { status: 302, headers: { Location: to } });
  if (url.includes('redir-bad')) return go('https://evil.example/x.ics');
  if (url.includes('redir-http')) return go('http://calendar.google.com/plain.ics');
  if (url.includes('redir-loop')) return go(url);
  if (url.includes('redir-ok')) return go('/calendar/ok.ics');
  if (url.includes('missing')) return new Response('nope', { status: 404 });
  if (url.includes('notcal')) return new Response('<html>hi</html>', { status: 200 });
  if (url.includes('huge')) return new Response('BEGIN:VCALENDAR\n' + 'x'.repeat(3 * 1024 * 1024 + 10), { status: 200 });
  const r = new Response(ICS, { status: 200, headers: { 'Content-Type': 'text/calendar' } });
  return r;
};
const APP = 'https://ezaide.app';
const call = (body, origin = APP, method = 'POST') => relay.fetch(new Request('https://cal.ezaide.app/', { method, headers: origin ? { Origin: origin, 'Content-Type': 'text/plain' } : {}, body: method === 'POST' ? body : undefined }));

let fails = 0, n = 0;
const check = (name, ok, extra = '') => { n++; if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + name + (ok ? '' : ' ' + extra)); };

let r = await call('https://calendar.google.com/calendar/ical/x%40group.calendar.google.com/private-abc/basic.ics');
check('R1 a Google calendar link comes back as the calendar, with CORS for the app and no caching', r.status === 200 && (await r.text()).startsWith('BEGIN:VCALENDAR') && r.headers.get('Access-Control-Allow-Origin') === APP && r.headers.get('Cache-Control') === 'no-store');
r = await call('webcal://p52-caldav.icloud.com/published/2/abc', 'https://zacharyminer10.github.io');
check('R2 an iCloud webcal:// link is fetched over https (family address allowed)', r.status === 200 && seen[seen.length - 1].startsWith('https://p52-caldav.icloud.com/'));
r = await call('https://example.com/cal.ics');
check('R3 links from other services are refused (not a general proxy)', r.status === 400 && /Google Calendar, iCloud and Outlook/.test(await r.text()));
r = await call('https://calendar.google.com/x.ics', 'https://evil.example');
check('R4 requests from other websites are refused and get no CORS header', r.status === 403 && !r.headers.get('Access-Control-Allow-Origin'));
r = await call('', APP, 'GET');
check('R5 only POST is accepted', r.status === 405);
r = await call('http://calendar.google.com/x.ics');
check('R6 plain http links are refused', r.status === 400);
r = await call('https://calendar.google.com/missing.ics');
check('R7 a reset or wrong link gets a clear message', r.status === 404 && /doesn’t exist/.test(await r.text()));
r = await call('https://calendar.google.com/notcal');
check('R8 something that isn’t a calendar is refused', r.status === 422);
r = await call('https://calendar.google.com/huge.ics');
check('R9 calendars over 3 MB are refused', r.status === 413);
r = await relay.fetch(new Request('https://cal.ezaide.app/', { method: 'OPTIONS', headers: { Origin: APP } }));
check('R10 the browser pre-check (OPTIONS) is answered for the app', r.status === 204 && r.headers.get('Access-Control-Allow-Origin') === APP);
r = await call('https://calendar.google.com/redir-bad');
check('R12 a redirect to another website is refused (each hop is checked, not just the last)', r.status === 502 && !seen.some(x => x.includes('evil.example')));
r = await call('https://calendar.google.com/redir-http');
check('R13 a redirect to plain http is refused', r.status === 502 && !seen.some(x => x.startsWith('http:')));
r = await call('https://calendar.google.com/redir-loop');
check('R14 a redirect loop stops after 3 hops', r.status === 502);
r = await call('https://calendar.google.com/redir-ok');
check('R15 a redirect within the same calendar service is followed', r.status === 200 && seen[seen.length - 1] === 'https://calendar.google.com/calendar/ok.ics');
const src = readFileSync(join(here, '..', 'relay', 'ical-relay.js'), 'utf8');
check('R11 the relay never logs or stores anything (no console, no KV/cache writes)', !/console\.|\.put\(|caches\.|KV/.test(src.replace(/\/\*[\s\S]*?\*\//g, '')));
console.log(`\n${n - fails}/${n} passed`);
process.exit(fails ? 1 : 0);
