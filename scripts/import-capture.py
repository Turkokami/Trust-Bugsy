"""Turn captured live-site markdown into src/clone/*.md with frontmatter.
usage: python3 -I import_capture.py CAPTURE_DIR OUT_DIR
"""
import json, os, re, sys

cap, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
media = {}
def norm(a): return re.sub(r'[’‘`]', "'", a).strip().lower()
mp = os.path.join(cap, '_media.json')
if os.path.exists(mp):
    raw = json.load(open(mp))
    if isinstance(raw, str):
        raw = json.loads(raw)
    for m in raw:
        a = (m.get('alt_text') or '').strip()
        if a:
            media.setdefault(a, m['source_url'])
            media.setdefault(norm(a), m['source_url'])

PLAN = {'/packages/', '/gold-package/', '/gold-plus/', '/platinum-package/', '/diamond-package/'}
LEGAL = {'/privacy-policy/', '/image-license/'}
CORE = {'/about/', '/contact/', '/reviews/', '/service-area/'}
COMM = re.compile(r'^/(commercial|hoa-condo|property-management|restaurants|healthcare|office-buildings|hotels|schools|retail|multi-family|government)')

# Blog posts live at root paths on the live site, so the post inventory is what
# tells a post from a service page. Neighborhood pages and the city x service
# pages are local landing pages, so they sit in the service-area tier.
try:
    from urllib.parse import urlparse as _up
    POSTS = {_up(x['link']).path for x in json.load(open(os.path.join(cap, '_inventory_posts.json')))}
except Exception:
    POSTS = set()
_SVC = r'(attic-insulation|attic-sanitation|spider-control|flea-tick-control|bee-wasp-removal|cockroach-control|ant-control|mosquito-control|rodent-control|termite-control)'
try:   # a city is a prefix that has several of these service pages (rules out drywood-termite-control etc.)
    from collections import Counter as _C
    _pref = _C(m.group(1) for x in json.load(open(os.path.join(cap, '_inventory_pages.json')))
               for m in [re.match(r'^/([a-z-]+)-' + _SVC + r'/$', _up(x['link']).path)] if m)
    CITIES = {k for k, v in _pref.items() if v >= 5}
except Exception:
    CITIES = set()
CITY_SVC = re.compile(r'^/(' + '|'.join(map(re.escape, sorted(CITIES))) + r')-' + _SVC + r'/$') if CITIES else re.compile(r'(?!)')
LOCAL_SVC = {'/residential-pest-control/', '/commercial-pest-control/'}

def classify(path):
    if path == '/': return 'home'
    if path in POSTS: return 'blog'
    if path in PLAN: return 'plan'
    if path in LEGAL: return 'legal'
    if path in CORE: return 'core'
    if path.startswith('/blogs/') or path.startswith('/blog/'): return 'blog'
    if path.startswith('/pest-library/'): return 'library'
    if path.startswith('/service-area/') or path.endswith('-fl-pest-control/') or re.match(r'^/(stuart|fort-pierce)-pest-control/$', path) or 'county' in path: return 'area'
    if COMM.match(path): return 'commercial'
    if path.endswith('-pest-control/') and path not in LOCAL_SVC: return 'area'
    if CITY_SVC.match(path): return 'area'
    return 'service'

def q(s):
    return json.dumps(s, ensure_ascii=False)

def plain(md):
    t = re.sub(r'!\[[^\]]*\]\([^)]*\)', '', md)
    t = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', t)
    return re.sub(r'[*_`#>]', '', t).strip()

def trim(s, n=158):
    s = re.sub(r'\s+', ' ', s).strip()
    if len(s) <= n: return s
    end = re.search(r'^.{60,185}?[a-z](?<!St)(?<!Ft)(?<!Mt)(?<!Dr)(?<!Mr)(?<!Co)\.(?=\s|$)', s)   # finish the first sentence if it nearly fits
    if end and not re.search(r'\b(St|Ft|Mt|Dr|Mr|Mrs|Inc|Co)\.$', end.group(0)): return end.group(0)
    cut = s[:n]
    dots = [i for i in range(len(cut) - 1) if cut[i:i+2] == '. ' and not re.search(r'\b(St|Ft|Mt|Dr|Mr|Mrs|Inc|Co)$', cut[:i])]
    dot = dots[-1] if dots else -1
    return (cut[:dot+1] if dot > 80 else cut[:cut.rfind(' ')].rstrip(',;:') + '…')

FORM_CTA = ('<div class="estimate-cta"><p><strong>Get your free estimate.</strong> Call '
            '<a href="tel:+15616548998">(561) 654-8998</a> (Palm Beach) or '
            '<a href="tel:+19547511620">(954) 751-1620</a> (Pompano Beach), or '
            '<a href="/contact/">send us a request</a>.</p></div>')
FORM_CONTACT = '<form class="estimate-form" data-lead-form action="https://formsubmit.co/contact@trustbugsy.com" method="post"><div class="row"><label>First Name<input name="first_name" autocomplete="given-name" required></label><label>Last Name<input name="last_name" autocomplete="family-name"></label></div><div class="row"><label>Email<input type="email" name="email" autocomplete="email" required></label><label>Phone Number<input type="tel" name="phone" autocomplete="tel" required></label></div><div class="row"><label>Address<input name="address" autocomplete="street-address"></label><label>Zip Code<input name="zip" autocomplete="postal-code" inputmode="numeric"></label></div><div class="row"><label>Are you a New Customer?<select name="new_customer"><option>Yes</option><option>No</option></select></label><label>Choose the Service<select name="service"><option>Ant Control</option><option>Cockroach Control &amp; Extermination</option><option>Spider Control &amp; Removal Services</option><option>Flea Control &amp; Extermination</option><option>Bee Removal &amp; Control</option><option>Bed Bug Extermination</option><option>Rat Control &amp; Extermination</option><option>Mosquito Control</option><option>Wasp Control &amp; Removal</option><option>Insulation Removal</option><option>Insulation Replacement</option><option>Attic Sanitation</option><option>Termite Control</option><option>Others</option></select></label></div><label>Message<textarea name="message" rows="4" placeholder="What&#39;s Bugging you?"></textarea></label><label class="consent"><input type="checkbox" name="consent" required> By submitting your information, you agree to receive notifications and promotional SMS from Bugsy’s Pest Solutions. You can reply "STOP" at any time to unsubscribe. I agree to the <a href="/privacy-policy/">Privacy Policy</a> and Terms &amp; Conditions</label><button class="btn btn-cta" type="submit">Submit</button><p class="form-note" role="status" hidden>We couldn’t send your request. Please call <a href="tel:+15616548998">(561) 654-8998</a>.</p></form>'
# Live redirects (seen in the browser 23 Nov 2026): old path -> page that answers.
REDIR = {'/rat-rodent-control/': '/rodent-control/', '/commercial-pest-control/': '/commercial/'}
# /service-area/<city>/ -> /<city>-fl-pest-control/ (seen by the capture agent, 23 Nov 2026)
for _c in ['coral-springs','davie','deerfield-beach','hollywood','miramar','pembroke-pines','plantation','pompano-beach','sunrise']:
    REDIR[f'/service-area/{_c}/'] = f'/{_c}-fl-pest-control/'
# Old WordPress addresses that live content still links to -> the local page
# for the same service or city (matched by name, Nov 24 2026).
SVC_MAP = {'mosquito-control': '/mosquito-control/', 'residential-pest-control': '/residential-pest-control/',
    'attic-sanitation': '/attic-sanitation-insulation-removal/', 'insulation-removal': '/attic-sanitation-insulation-removal/',
    'insulation-replacement': '/insulation-replacement/', 'rat-control-extermination': '/rodent-control/', 'rodent-control': '/rodent-control/',
    'ant-control': '/ant-control/', 'termite-control': '/termite-control/', 'cockroach-control-extermination': '/cockroach-control-extermination/',
    'wasp-control-removal': '/wasp-bee-removal/', 'commercial-pest-control': '/commercial/', 'flea-control-extermination': '/flea-control-extermination/',
    'bed-bug-extermination': '/bed-bug-extermination/', 'bee-removal-control': '/bee-hive-removal/', 'bee-removal': '/bee-hive-removal/',
    'spider-control-removal-services': '/spider-control-removal/', 'no-tent-termite-treatment': '/no-tent-termite-treatment/'}
for _k, _v in SVC_MAP.items(): REDIR[f'/service/{_k}/'] = _v
for _c in ['boca-raton','lake-worth-beach','delray-beach','boynton-beach','palm-beach-gardens','jupiter','wellington','royal-palm-beach',
           'greenacres','west-palm-beach','port-st-lucie','broward-county','fort-lauderdale','sunrise','coral-springs','deerfield-beach',
           'pembroke-pines','plantation','miramar','davie','hollywood','pompano-beach']:
    REDIR.setdefault(f'/service-area/{_c}/', f'/{_c}-fl-pest-control/')
    REDIR[f'/service-area/{_c}-fl-pest-control/'] = f'/{_c}-fl-pest-control/'
REDIR['/service-area/fort-lauderdale/'] = '/fort-lauderdale-pest-control/'
REDIR['/blogs/'] = '/blog/'
REDIR['/pest-control-service-areas/'] = '/service-area/'
for _c in ['schools-childcare','retail-stores-shopping-centers','restaurants-food-service','property-management','office-buildings',
           'multi-family-properties-hoas','hotels-hospitality','healthcare-facilities','government-buildings','warehouses-distribution-centers']:
    REDIR[f'/{_c}/'] = f'/commercial/{_c}/'
# Old live addresses with no page of their own here -> the preview page for the
# same service and place, or the nearest hub (Nov 24 2026).
for _s, _d in {'wasp-control': 'bee-wasp-removal', 'bee-control': 'bee-wasp-removal', 'termite-control': 'termite-control',
               'spider-control': 'spider-control', 'rat-control-extermination': 'rodent-control', 'mosquito-control': 'mosquito-control',
               'insulation-removal': 'attic-insulation', 'flea-control': 'flea-tick-control', 'cockroach-control': 'cockroach-control',
               'attic-sanitation': 'attic-sanitation'}.items():
    REDIR[f'/lake-worth-beach-fl-pest-control/{_s}/'] = f'/lake-worth-beach-{_d}/'
REDIR.update({
    '/lake-worth-beach-fl-pest-control/bed-bug-extermination/': '/bed-bug-extermination/',
    '/rodent-control-boca-raton/': '/boca-raton-rodent-control/',
    '/cockroach-control-lake-worth/': '/lake-worth-beach-cockroach-control/',
    '/ant-control-lake-worth/': '/lake-worth-beach-ant-control/',
    '/ant-control/lake-worth-beach/': '/lake-worth-beach-ant-control/',
    '/effective-pest-control-west-palm-beach/': '/west-palm-beach-fl-pest-control/',
    '/pest-identification-west-palm-beach-lake-worth/': '/pest-library/',
    '/service-area/st-lucie-county/': '/service-area/',
    '/pest-control/': '/',
    '/lawn-care/fire-ant-control/': '/pest-library/fire-ants/',
    '/lawn-care/whitefly-control/': '/pest-library/',
    '/lawn-care/lawn-insect-control/': '/pest-library/',
    '/author/zach/': '/about/',
})
CATEGORY_TO = '/blog/'   # /category/<topic>/ archives -> the blog index
# Pictures whose alt text is only a file name: matched to the media file of that name.
MEDIA_BY_NAME = {
    'Rectangle 369': 'https://trustbugsy.com/wp-content/uploads/2025/04/Rectangle-369.svg',
    '2023-04-06 (1)': 'https://trustbugsy.com/wp-content/uploads/2025/03/2023-04-06-1.svg',
    '405200986 1098497541509970 6333982755521491757 n': 'https://trustbugsy.com/wp-content/uploads/2025/03/405200986_1098497541509970_6333982755521491757_n.svg',
}
done_paths = set()
missing = set()
known = set()
for fn in os.listdir(cap):
    if fn.endswith('.md') and not fn.startswith('_'):
        mm = re.search(r'^url:\s*(\S+)', open(os.path.join(cap, fn), encoding='utf-8').read(), re.M)
        if mm:
            pth = re.sub(r'^https?://[^/]+', '', mm.group(1)) or '/'
            pth = pth if pth.endswith('/') else pth + '/'
            known.add(REDIR.get(pth, pth))
offsite = set()
for fn in sorted(os.listdir(cap)):
    if not fn.endswith('.md') or fn.startswith('_'): continue
    src = open(os.path.join(cap, fn), encoding='utf-8').read()
    m = re.match(r'^---\n(.*?)\n---\n?(.*)$', src, re.S)
    if not m:
        print('skip (no frontmatter):', fn); continue
    meta = dict(re.findall(r'^(\w+):\s*(.*)$', m.group(1), re.M))
    body = m.group(2)
    body = re.sub(r'<!--.*?-->', '', body, flags=re.S)            # capture notes
    body = re.sub(r'<!--.*$', '', body, flags=re.S)               # unterminated note at end
    body = re.sub(r'^(Image carousel|Package badge carousel)[^\n]*:\s*$', '', body, flags=re.M)
    body = re.sub(r'^\[(Embedded map iframe|Play Video button)\]\s*$', '', body, flags=re.M)
    body = re.sub(r'^\(All Google reviews[^\n]*\)\s*$', '', body, flags=re.M)
    body = re.sub(r'^\[FORM: ?([^,\]]+)[^\n]*$', lambda f: FORM_CONTACT if 'contact' in f.group(1).lower() else FORM_CTA, body, flags=re.M)
    body = re.sub(r'\]\(tel:\)', '](tel:+15616548998)', body)
    body = re.sub(r'^(Trust logos:|Scrolling ticker \(repeated\):.*|Before/After image comparison slider:.*)\s*$', '', body, flags=re.M)
    body = re.sub(r'\]\(#(?:elementor-action|popup)[^)]*\)', '](/contact/)', body)   # live popups -> contact page
    body = re.sub(r'(?<!!)\[\]\([^)]*\)', '', body)
    # Cloudflare-protected email links only work on the live server; drop the list item / link.
    body = re.sub(r'^\s*-\s*[^\n]*\]\(/cdn-cgi/l/email-protection[^)]*\)\s*$', '', body, flags=re.M)
    body = re.sub(r'\[[^\]]*\]\(/cdn-cgi/l/email-protection[^)]*\)', '', body)                                 # empty-text links (icon buttons)
    body = body.replace('](http://mailto:', '](mailto:').replace('](https://mailto:', '](mailto:')
    body = re.sub(r'^\s*-\s*$', '', body, flags=re.M)                               # list items left empty
    body = re.sub(r'\n{3,}', '\n\n', body).strip() + '\n'
    url = meta.get('url', '').strip()
    path = re.sub(r'^https?://[^/]+', '', url) or '/'
    if not path.endswith('/'): path += '/'
    path = REDIR.get(path, path)
    if path in done_paths:
        print('skip duplicate of', path, '(', fn, ')'); continue
    done_paths.add(path)
    title = meta.get('title', '').strip()
    title = re.sub(r'\s*[-|–]\s*Bugsy.*$', '', title) if len(title) > 60 else title
    # Some live templates print the SEO title as a first h1 and the real
    # headline as a second one. Keep one h1: drop the title copy.
    _h1s = re.findall(r'^# (.+)$', body, re.M)
    if len(_h1s) > 1 and norm(re.sub(r'[*_`]', '', _h1s[0])) == norm(title):
        body = re.sub(r'^# ' + re.escape(_h1s[0]) + r'\s*\n', '', body, count=1, flags=re.M)
    h1m = re.search(r'^# (.+)$', body, re.M)
    if h1m:   # any further h1s become h2s, so each page has exactly one
        _a, _b = body[:h1m.end()], body[h1m.end():]
        body = _a + re.sub(r'^# ', '## ', _b, flags=re.M)
    h1 = h1m.group(1).strip() if h1m else re.split(r'\s+[-|–]\s+', title)[0].strip()
    show_h1 = not h1m and typ != 'home'   # live page has no h1: the template prints this one
    h1 = re.sub(r'[*_`]', '', h1).strip()
    typ = classify(path)
    if typ == 'home' and h1m:
        body = body.replace(h1m.group(0), '', 1)
    # images: alt -> live src
    def img(mm):
        alt = mm.group(1).strip()
        if mm.group(2).startswith('http'): return mm.group(0)
        if mm.group(2).startswith('/wp-content/'): return f'![{alt}](https://trustbugsy.com{mm.group(2)})'
        u = media.get(alt) or media.get(norm(alt)) or MEDIA_BY_NAME.get(alt)
        if not u:
            missing.add(alt); return ''
        return f'![{alt}]({u})'
    body = re.sub(r'!\[([^\]]*)\]\(([^)]*)\)', img, body)
    # internal links -> relative
    def link(pth):
        pth = pth or '/'
        if pth.startswith('/wp-content/'):
            return '](https://trustbugsy.com' + pth + ')'
        base = pth.split('#')[0].split('?')[0]
        if not base.endswith('/'): base += '/'
        if base in REDIR:
            pth = base = REDIR[base]
        if base.startswith('/category/'):
            pth = base = CATEGORY_TO
        if base in known:
            return '](' + pth + ')'
        offsite.add(base)
        return '](https://trustbugsy.com' + pth + ')'
    body = re.sub(r'\]\(https?://(?:www\.)?trustbugsy\.com(/[^)\s]*)?\)', lambda mm: link(mm.group(1)), body)
    body = re.sub(r'\]\((/[^)\s]*)\)', lambda mm: link(mm.group(1)), body)
    body = body.replace('[Fort Lauderdale](/hollywood-fl-pest-control/)', '[Fort Lauderdale](/fort-lauderdale-pest-control/)')   # live link slip
    # FAQs
    faqs = []
    for fm in re.finditer(r'^### Q: (.+?)\n(.*?)(?=^#{1,3} |\Z)', body, re.S | re.M):
        a = plain(re.split(r'\n\s*\n', fm.group(2).strip())[0])
        if a and 'ANSWER NOT CAPTURED' not in a:
            faqs.append({'q': fm.group(1).strip(), 'a': re.sub(r'\s+', ' ', a)})
    body = re.sub(r'^### Q: ', '### ', body, flags=re.M)
    # description: first real paragraph
    desc = ''
    for para in re.split(r'\n\s*\n', body):
        p = para.strip()
        if not p or p.startswith(('#', '!', '-', '[', '|', '>', '<', '*')): continue
        t = plain(p)
        if len(t) > 60: desc = trim(t); break
    desc = desc or trim(h1)
    firstimg = re.search(r'!\[[^\]]*\]\((https?://[^)]+)\)', body)
    fmlines = ['---', f'path: {q(path)}', f'title: {q(title)}', f'description: {q(desc)}', f'type: {q(typ)}', f'h1: {q(h1)}'] + (['showH1: true'] if show_h1 else [])
    if typ in ('service', 'commercial'): fmlines.append(f'service: {q(h1)}')
    if firstimg: fmlines.append(f'image: {q(firstimg.group(1))}')
    if faqs: fmlines.append('faqs: ' + json.dumps(faqs, ensure_ascii=False))
    if typ == 'blog':   # byline as the post shows it, e.g. "By Zach · March 3, 2025"
        from datetime import datetime as _dt
        bl = re.search(r'^By\s+([^·•|\n]+?)\s*(?:[·•|]\s*([A-Z][a-z]+ \d{1,2}, \d{4}))?\s*$', body, re.M)
        pub = None
        if bl:
            fmlines.append(f'author: {q(bl.group(1).strip())}')
            try: pub = _dt.strptime(bl.group(2), '%B %d, %Y').date().isoformat() if bl.group(2) else None
            except ValueError: pub = None
        dm = re.match(r'\d{4}-\d{2}-\d{2}', meta.get('date', '').strip())   # from the post's JSON, if recorded
        pub = pub or (dm.group(0) if dm else None)
        if pub: fmlines.append(f'published: {q(pub)}')
    fmlines.append('---')
    slug = 'home' if path == '/' else path.strip('/').replace('/', '__')
    open(os.path.join(out, slug + '.md'), 'w', encoding='utf-8').write('\n'.join(fmlines) + '\n\n' + body)
    print(f'{typ:10} {path}  faqs={len(faqs)}')
print('links left pointing at the live site (page not copied yet):', len(offsite), sorted(offsite))
if missing:
    print('images with no src match:', len(missing))
    for a in sorted(missing)[:30]: print('  -', a)
