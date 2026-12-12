// Website quote-form handler: emails each lead to contact@trustbugsy.com via Resend.
// Needs the RESEND_API_KEY environment variable (Vercel → Settings → Environment Variables).
// Accepts JSON (the site's script) or a plain form post (no-JS fallback → /thank-you/).

const TO = 'contact@trustbugsy.com';
const FROM = "Bugsy's Website <leads@trustbugsy.com>";
const ALLOWED_HOSTS = /(^|\.)trustbugsy\.com$|\.vercel\.app$|^localhost(:\d+)?$/;
const LABELS = {
  name: 'Name', first_name: 'First name', last_name: 'Last name', email: 'Email', phone: 'Phone',
  address: 'Address', zip: 'Zip code', service: 'Service', new_customer: 'New customer?',
  existing_customer: 'Existing customer?', message: 'Message', page: 'Page',
};

// Basic rate limit: at most 5 posts per IP per 10 minutes, per function instance.
// Best-effort (instances don't share memory) but it stops a single-source flood.
const WINDOW_MS = 10 * 60 * 1000, MAX_HITS = 5;
const hits = new Map();
function limited(ip) {
  const now = Date.now();
  const list = (hits.get(ip) || []).filter((t) => now - t < WINDOW_MS);
  list.push(now); hits.set(ip, list);
  if (hits.size > 5000) for (const [k, v] of hits) if (now - v[v.length - 1] > WINDOW_MS) hits.delete(k);
  return list.length > MAX_HITS;
}

const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const clip = (s, n) => String(s ?? '').trim().slice(0, n);

async function readBody(req) {
  if (req.body && typeof req.body === 'object') return req.body;
  const raw = typeof req.body === 'string' ? req.body : await new Promise((resolve) => {
    let d = ''; req.on('data', (c) => { d += c; if (d.length > 20000) req.destroy(); }); req.on('end', () => resolve(d));
  });
  const type = req.headers['content-type'] || '';
  if (type.includes('application/json')) { try { return JSON.parse(raw || '{}'); } catch { return {}; } }
  return Object.fromEntries(new URLSearchParams(raw));
}

export default async function handler(req, res) {
  const wantsJson = (req.headers.accept || '').includes('application/json');
  const done = (status, body) => {
    if (wantsJson) return res.status(status).json(body);
    res.statusCode = 303; res.setHeader('Location', body.ok ? '/thank-you/' : '/contact/?sent=0'); return res.end();
  };
  if (req.method !== 'POST') { res.setHeader('Allow', 'POST'); return res.status(405).json({ ok: false, error: 'method' }); }

  // Only accept posts from the site itself.
  const origin = req.headers.origin || req.headers.referer || '';
  try { if (origin && !ALLOWED_HOSTS.test(new URL(origin).host)) return done(403, { ok: false, error: 'origin' }); } catch { /* no origin: allow */ }

  const ip = String(req.headers['x-forwarded-for'] || req.socket?.remoteAddress || '').split(',')[0].trim();
  if (ip && limited(ip)) return done(429, { ok: false, error: 'rate' });

  const b = await readBody(req);
  if (clip(b.secondary_ref, 200)) return done(200, { ok: true }); // honeypot: pretend success, send nothing

  const f = {};
  for (const k of Object.keys(LABELS)) { const v = clip(b[k], k === 'message' ? 3000 : 300); if (v) f[k] = v; }
  const name = f.name || [f.first_name, f.last_name].filter(Boolean).join(' ');
  const emailOk = f.email && /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(f.email);
  const phoneOk = f.phone && f.phone.replace(/\D/g, '').length >= 7;
  if (!name || (!emailOk && !phoneOk)) return done(400, { ok: false, error: 'missing' });
  if (!b.consent) return done(400, { ok: false, error: 'consent' });

  const key = process.env.RESEND_API_KEY;
  if (!key) { console.error('RESEND_API_KEY is not set'); return done(500, { ok: false, error: 'config' }); }

  if (!f.page) f.page = String(req.headers.referer || '').slice(0, 300) || undefined;
  if (!f.page) delete f.page;
  const rows = Object.entries(f).map(([k, v]) => `<tr><th align="left" style="padding:6px 12px;background:#f4f4f4;border:1px solid #ddd;vertical-align:top">${LABELS[k]}</th><td style="padding:6px 12px;border:1px solid #ddd;white-space:pre-wrap">${esc(v)}</td></tr>`).join('');
  const html = `<p>New request from the trustbugsy.com website.</p><table style="border-collapse:collapse;font:14px/1.4 Arial,sans-serif">${rows}</table>`;
  const text = Object.entries(f).map(([k, v]) => `${LABELS[k]}: ${v}`).join('\n');

  try {
    const r = await fetch('https://api.resend.com/emails', {
      method: 'POST',
      headers: { Authorization: `Bearer ${key}`, 'Content-Type': 'application/json' },
      body: JSON.stringify({
        from: FROM, to: [TO], subject: `New website request: ${f.service || 'quote'} from ${name}`.slice(0, 180),
        html, text, ...(emailOk ? { reply_to: f.email } : {}),
      }),
    });
    if (!r.ok) { console.error('Resend error', r.status, await r.text()); return done(502, { ok: false, error: 'send' }); }
    return done(200, { ok: true });
  } catch (e) {
    console.error('Resend request failed', e); return done(502, { ok: false, error: 'send' });
  }
}
