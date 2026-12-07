"""One-off seeding of data/sitemap_lastmod.json from git history.

generate_site.py keeps the manifest current (a URL's date moves only when the
fingerprint of its content changes). This script back-fills real dates for URLs
that already existed, so the first manifest is not "everything changed today":

* event pages: the date of the last commit that changed the event record
  (fixed/astro data) or its DEEP entry; today if the working tree differs from HEAD;
* other pages: the date of the last commit that changed the published HTML
  (docs/<path>/index.html); today if the freshly built file differs from HEAD;
* home and category hubs keep their build date (their member lists change with the
  index set).

Run after a build:  python3 tools/generate_site.py && python3 tools/seed_lastmod.py
then build again so the fingerprints are re-checked against the seeded dates.
"""
import json, os, subprocess, datetime as dt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = 'https://daysuntil.bond'
MAN = os.path.join(ROOT, 'data', 'sitemap_lastmod.json')
TODAY = dt.date.today().isoformat()
DATA_FILES = ['data/deep_content.json', 'data/fixed_events.json', 'data/astro_events.json']


def git(*a):
    return subprocess.run(['git', *a], cwd=ROOT, capture_output=True, text=True).stdout


def load_at(rev, path):
    try:
        return json.loads(git('show', f'{rev}:{path}') or 'null')
    except json.JSONDecodeError:
        return None


def state(deep, fixed, astro, slug):
    rec = next((e for e in (fixed or []) + (astro or []) if e.get('slug') == slug), None)
    return json.dumps([rec, (deep or {}).get(slug)], sort_keys=True)


commits = [l.split() for l in git('log', '--reverse', '--format=%H %cs', '--', *DATA_FILES).splitlines()]
snapshots = [(d, load_at(h, DATA_FILES[0]), load_at(h, DATA_FILES[1]), load_at(h, DATA_FILES[2])) for h, d in commits]
cur = [json.load(open(os.path.join(ROOT, f))) for f in DATA_FILES]
head = [load_at('HEAD', f) for f in DATA_FILES]

man = json.load(open(MAN))
cats = {'holidays', 'moon', 'eclipses', 'planets', 'meteor-showers', 'seasons', 'gaming', 'movies', 'sports'}
for url, rec in man.items():
    path = url[len(SITE):].strip('/')
    if path == '' or path in cats:
        continue
    slug_exists = any(e.get('slug') == path for e in cur[1] + cur[2])
    if slug_exists:
        if state(*cur, path) != state(*head, path):
            rec['date'] = TODAY
            continue
        last, prev = None, None
        for d, dp, fx, ast in snapshots:
            s = state(dp, fx, ast, path)
            if s != prev:
                last, prev = d, s
        rec['date'] = last or TODAY
    else:
        f = f'docs/{path}/index.html'
        built = open(os.path.join(ROOT, f), encoding='utf-8').read() if os.path.exists(os.path.join(ROOT, f)) else None
        if built is not None and built != git('show', f'HEAD:{f}'):
            rec['date'] = TODAY
        else:
            rec['date'] = git('log', '-1', '--format=%cs', '--', f).strip() or TODAY

json.dump(man, open(MAN, 'w'), indent=0, sort_keys=True)
open(MAN, 'a').write('\n')
print('seeded', len(man), 'URLs')
