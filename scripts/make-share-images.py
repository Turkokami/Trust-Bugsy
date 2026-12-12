"""Build favicons and 1200x630 JPEG social share images.

Run from the repo root:  python3 scripts/make-share-images.py <path-to-Bugsy-B-Logo.webp>
Writes public/favicon*, public/apple-touch-icon.png, public/android-chrome-*.png,
public/site.webmanifest, public/og/*.jpg and src/data/share-images.json.
Page images that aren't in public/ (remote) fall back to the default share image.
"""
import glob, hashlib, json, os, re, sys
from PIL import Image, ImageDraw, ImageOps

W, H = 1200, 630
logo_src = sys.argv[1]

# ---- favicons (B mark on black square, from the site's own Bugsy-B-Logo) ----
mark = Image.open(logo_src).convert('RGB')
for size, name in [(16, 'favicon-16x16.png'), (32, 'favicon-32x32.png'), (180, 'apple-touch-icon.png'),
                   (192, 'android-chrome-192x192.png'), (512, 'android-chrome-512x512.png')]:
    mark.resize((size, size), Image.LANCZOS).save(f'public/{name}', optimize=True)
mark.save('public/favicon.ico', sizes=[(16, 16), (32, 32), (48, 48)])
json.dump({
    'name': "Bugsy's Pest Solutions", 'short_name': "Bugsy's",
    'icons': [{'src': '/android-chrome-192x192.png', 'sizes': '192x192', 'type': 'image/png'},
              {'src': '/android-chrome-512x512.png', 'sizes': '512x512', 'type': 'image/png'}],
    'theme_color': '#000000', 'background_color': '#000000', 'display': 'browser', 'start_url': '/',
}, open('public/site.webmanifest', 'w'), indent=2)

# ---- share images ----
def cover(im):
    return ImageOps.fit(im.convert('RGB'), (W, H), Image.LANCZOS, centering=(0.5, 0.45))

def save(im, name):
    im.save(f'public/og/{name}', 'JPEG', quality=82, optimize=True, progressive=True)
    return f'/og/{name}'

# Default: hero photo with a dark band and the BUGSY'S wordmark.
hero = cover(Image.open('public/wp-content/uploads/2025/03/IMG_6694-min-scaled.webp'))
band = Image.new('L', (W, H), 0)
d = ImageDraw.Draw(band)
for y in range(H):  # bottom gradient
    d.line([(0, y), (W, y)], fill=int(max(0, (y - H * 0.45) / (H * 0.55)) * 200))
hero.paste(Image.new('RGB', (W, H), (0, 0, 0)), (0, 0), band)
word = Image.open('public/wp-content/uploads/2025/03/Group-344.webp').convert('RGBA')
word = word.resize((int(word.width * 1.15), int(word.height * 1.15)), Image.LANCZOS)
hero.paste(word, (40, H - word.height - 36), word)
mapping = {'default': save(hero, 'default.jpg')}

seen = {}
for f in sorted(glob.glob('src/clone/*.md')):
    m = re.search(r'^image:\s*"([^"]*)"', open(f).read(), re.M)
    if not m or not m.group(1) or m.group(1) in mapping:
        continue
    url = m.group(1)
    if '/wp-content/uploads/' not in url:
        continue  # remote image: default is used
    p = 'public/wp-content/uploads/' + url.split('/wp-content/uploads/')[1]
    if not os.path.exists(p) or p.endswith('.svg'):
        continue
    name = re.sub(r'[^a-z0-9-]+', '-', os.path.splitext(os.path.basename(p))[0].lower()).strip('-')[:60]
    name = f'{name}-{hashlib.sha1(url.encode()).hexdigest()[:6]}.jpg'
    mapping[url] = save(cover(Image.open(p)), name)

json.dump(mapping, open('src/data/share-images.json', 'w'), indent=1)
print('share images:', len(mapping), 'size MB:', round(sum(os.path.getsize('public' + v) for v in mapping.values()) / 1e6, 1))
