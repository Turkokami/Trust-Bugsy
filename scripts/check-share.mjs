// Post-build sweep: every HTML page in dist/ must carry complete Open Graph +
// Twitter tags whose image exists in dist/, is a 1200x630 JPEG, plus favicons.
import fs from 'node:fs'; import path from 'node:path';
const dist = 'dist', SITE = 'https://trustbugsy.com';
const files = []; (function walk(d){ for (const f of fs.readdirSync(d,{withFileTypes:true})) { const p=path.join(d,f.name); if (f.isDirectory()) walk(p); else if (f.name.endsWith('.html')) files.push(p);} })(dist);
const need = ['og:type','og:site_name','og:title','og:description','og:url','og:image','og:image:secure_url','og:image:type','og:image:width','og:image:height','og:image:alt','og:locale'];
const tw = ['twitter:card','twitter:title','twitter:description','twitter:image','twitter:image:alt'];
const meta = (h,k,attr)=>{ const m=h.match(new RegExp(`<meta ${attr}="${k.replace(/:/g,'\\:')}" content="([^"]*)"`)); return m?m[1]:null; };
const jpegSize = (b)=>{ let i=2; while(i<b.length){ if(b[i]!==0xFF){i++;continue;} const mk=b[i+1]; const len=b.readUInt16BE(i+2); if(mk>=0xC0&&mk<=0xCF&&![0xC4,0xC8,0xCC].includes(mk)) return [b.readUInt16BE(i+7), b.readUInt16BE(i+5)]; i+=2+len;} return null; };
const problems = {}; const add=(k,f)=>{(problems[k]??=[]).push(f)};
const imgs = new Set(); let checked=0;
for (const f of files) {
  const h = fs.readFileSync(f,'utf8'); const rel='/'+path.relative(dist,f).replace(/index\.html$/,'').replace(/\\/g,'/');
  if (/http-equiv="refresh"/.test(h) && !/<title>/.test(h)) continue; // redirect stub
  checked++;
  for (const k of need) if (!meta(h,k,'property')) add('missing '+k, rel);
  for (const k of tw) if (!meta(h,k,'name')) add('missing '+k, rel);
  const img = meta(h,'og:image','property'); const url=meta(h,'og:url','property'); const canon=(h.match(/<link rel="canonical" href="([^"]+)"/)||[])[1];
  if (url && canon && url!==canon) add('og:url != canonical', rel);
  if (img) { if (!img.startsWith(SITE+'/')) add('og:image not absolute on site', rel+' '+img); else imgs.add(img.slice(SITE.length)); }
  if (meta(h,'twitter:image','name')!==img) add('twitter:image != og:image', rel);
  for (const l of ['rel="icon" href="/favicon.ico"','href="/favicon-32x32.png"','rel="apple-touch-icon" href="/apple-touch-icon.png"','rel="manifest" href="/site.webmanifest"']) if (!h.includes(l)) add('missing '+l, rel);
  const desc=meta(h,'og:description','property')||''; if (desc.length<50) add('short og:description (<50)', rel);
}
for (const i of imgs) { const p=path.join(dist,i); if(!fs.existsSync(p)){add('share image file missing',i);continue;} const s=jpegSize(fs.readFileSync(p)); if(!s||s[0]!==1200||s[1]!==630) add('share image not 1200x630 JPEG',i+' '+s); }
for (const [f,dims] of [['favicon.ico',null],['favicon-16x16.png',16],['favicon-32x32.png',32],['apple-touch-icon.png',180],['android-chrome-192x192.png',192],['android-chrome-512x512.png',512],['site.webmanifest',null]]) { const p=path.join(dist,f); if(!fs.existsSync(p)) {add('icon file missing',f);continue;} if(dims){ const b=fs.readFileSync(p); const w=b.readUInt32BE(16),hh=b.readUInt32BE(20); if(w!==dims||hh!==dims) add('icon wrong size',f+' '+w+'x'+hh);} }
console.log('pages checked:', checked, '| distinct share images:', imgs.size);
const keys=Object.keys(problems); if(!keys.length){ console.log('ALL SHARE + ICON CHECKS PASSED'); process.exit(0); }
for (const k of keys) console.log('FAIL', k, problems[k].length, 'e.g.', problems[k].slice(0,3).join(', '));
process.exit(1);
