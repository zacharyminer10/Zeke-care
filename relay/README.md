# Calendar relay (cal.ezaide.app)

The app's "Appointments calendar" option reads a Google Calendar, iCloud or Outlook iCal link. A web app on the
iPad isn't allowed to read those links directly, so it asks this small relay, which fetches the calendar and
hands it straight back. It stores nothing and keeps no logs. The link stays on the iPad.

`ical-relay.js` is the whole relay (a Cloudflare Worker). Tests: `node tests/ical_relay_test.mjs`.

## Set it up once (Cloudflare dashboard, about 5 minutes)

1. Cloudflare dashboard → **Workers & Pages** → **Create** → **Create Worker**. Name it `ezaide-calendar` → **Deploy**.
2. **Edit code** → delete what's there → paste all of `relay/ical-relay.js` → **Deploy**.
3. The Worker → **Settings** → **Domains & Routes** → **Add** → **Custom domain** → `cal.ezaide.app` → **Add domain**.
   Cloudflare creates the `cal` DNS record itself. Leave the existing ezaide.app records as they are ("DNS only").
4. The Worker → **Settings** → **Observability**: make sure **Workers Logs** is **off**. The App Store privacy label says "Data Not Collected", which is only true while this stays off. Check it before every App Store submission.

Check: open https://cal.ezaide.app/ in a browser. It should say "Use POST." That means it's running.

## Changing it

Edit `relay/ical-relay.js` here (run the tests), then paste it into the Worker again and Deploy.
The app's address for it is `ICAL_RELAY` in `index.html`. Allowed app addresses are `ORIGINS` in the relay.
