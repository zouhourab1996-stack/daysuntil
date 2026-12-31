"""Redirect stubs for guessable / legacy URLs that Google reports as 404.

GSC "Not found (404)" on daysuntil.bond listed URLs such as /days-until-christmas
that never existed on this build. GitHub Pages has no server redirects, so each
alias gets a tiny HTML page with meta refresh 0 + rel=canonical + location.replace
to the current next-occurrence page. Stubs are NOT added to the sitemap and are
rewritten on every build, so their targets roll forward to the next year.

Run standalone (python3 tools/legacy_redirects.py) or from generate_site.py.
"""
import os, re, json, datetime as dt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
OUT = os.path.join(ROOT, 'docs')
SITE = 'https://daysuntil.bond'

# Friendly names people (and old links) use -> event base slug
EXTRA_ALIASES = {
    'christmas': 'christmas-day',
    'thanksgiving': 'us-thanksgiving',
    'new-years': 'new-year',
    'new-years-eve': 'new-year',
    'nye': 'new-year',
    '4th-of-july': 'us-independence-day',
    'fourth-of-july': 'us-independence-day',
    'independence-day': 'us-independence-day',
    'valentines': 'valentines-day',
    'gta-6': 'gta-6-release',
    'gta6': 'gta-6-release',
    'super-bowl': 'super-bowl-lxi',
    'olympics': 'la28-olympics-opening',
    'mothers-day': 'mothers-day',
    'fathers-day': 'fathers-day',
    'dune-3': 'dune-part-three',
}


def _base(slug):
    return re.sub(r'-(\d{4})$', '', slug)


def _event_dt(e):
    if e['kind'] == 'datetime':
        return dt.datetime.fromisoformat(e['utc'].replace('Z', '')).replace(tzinfo=dt.timezone.utc)
    y, m, d = map(int, e['date'].split('-'))
    return dt.datetime(y, m, d, tzinfo=dt.timezone.utc)


def next_of():
    events = []
    for f in ('astro_events.json', 'fixed_events.json'):
        events += json.load(open(os.path.join(DATA, f)))
    now = dt.datetime.now(dt.timezone.utc)
    groups = {}
    for e in events:
        groups.setdefault(_base(e['slug']), []).append(e)
    out = {}
    for b, items in groups.items():
        fut = sorted([x for x in items if _event_dt(x) >= now], key=_event_dt)
        out[b] = (fut[0] if fut else max(items, key=_event_dt))['slug']
    return out


def stub(target_url):
    return f'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>Countdown moved | DaysUntil</title>
<meta name="description" content="This countdown has moved to its current canonical page. Follow the link for the live countdown and event details.">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="canonical" href="{target_url}">
<meta name="robots" content="noindex,follow">
<meta http-equiv="refresh" content="0; url={target_url}">
<script>location.replace("{target_url}")</script>
</head><body><main><h1>This countdown has moved</h1><p>The current live countdown is available at <a href="{target_url}">this page</a>.</p><p>This legacy address is kept only to forward visitors and search engines to the current canonical event page.</p></main></body></html>
'''


def aliases():
    nxt = next_of()
    pairs = {}
    for base, slug in nxt.items():
        pairs[f'days-until-{base}'] = slug
        pairs[f'how-many-days-until-{base}'] = slug
        if base != slug:            # year-suffixed series: bare base name too
            pairs[base] = slug
    for alias, base in EXTRA_ALIASES.items():
        if base in nxt:
            pairs[f'days-until-{alias}'] = nxt[base]
            pairs[f'how-many-days-until-{alias}'] = nxt[base]
            pairs.setdefault(alias, nxt[base])
    # Same-day duplicate: /new-years-day-YYYY/ is noindex with canonical to
    # /new-year-YYYY/, so stubs must land on the canonical owner directly,
    # not chain through the noindex page.
    for alias, slug in list(pairs.items()):
        m = re.match(r'new-years-day-(\d{4})$', slug)
        if m:
            pairs[alias] = f'new-year-{m.group(1)}'
    return pairs


def write_stubs(out=OUT):
    n = 0
    for alias, slug in sorted(aliases().items()):
        d = os.path.join(out, alias)
        idx = os.path.join(d, 'index.html')
        # never overwrite a real page (hand-written guides, categories, events)
        if os.path.exists(idx) and 'http-equiv="refresh"' not in open(idx, errors='ignore').read():
            continue
        if alias == slug:
            continue
        os.makedirs(d, exist_ok=True)
        open(idx, 'w').write(stub(f'{SITE}/{slug}/'))
        n += 1
    print(f'legacy redirects: {n} stub pages written')
    return n


# Cannibalisation fix (Dec 2026): hand-written "how-many-days-until-*" articles that
# competed with the event page for the same query. One page per topic: each old URL
# becomes a redirect stub (meta refresh 0 + canonical + location.replace, the GitHub
# Pages equivalent of a 301) to the event page that now carries the merged content.
CONSOLIDATED = {
    'how-many-days-until-christmas-2026': 'christmas-day-2026',
    'how-many-days-until-2027': 'new-year-2027',
    'how-many-days-until-black-friday-2026': 'black-friday-2026',
    'how-many-days-until-cyber-monday-2026': 'cyber-monday-2026',
}


def write_consolidated_stubs(out=OUT):
    n = 0
    for alias, slug in sorted(CONSOLIDATED.items()):
        d = os.path.join(out, alias)
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, 'index.html'), 'w').write(stub(f'{SITE}/{slug}/'))
        n += 1
    print(f'consolidated redirects: {n} stub pages written')
    return n


VARIANT_KINDS = ('weeks', 'weekdays', 'sleeps')


def write_stale_variant_stubs(out=OUT, fresh=None):
    """Passed events keep their old /<slug>/{weeks,weekdays,sleeps}/ and
    /when-is/<slug>/ folders from earlier builds (the generator only writes
    variants for upcoming events and never deletes). Those stale pages showed
    wrong counts, were indexable and sat outside the sitemap. Turn each one into
    a redirect stub to the same variant of the next occurrence (or its main page)."""
    events = []
    for f in ('astro_events.json', 'fixed_events.json'):
        events += json.load(open(os.path.join(DATA, f)))
    now = dt.datetime.now(dt.timezone.utc)
    nxt = next_of()
    n = 0
    for e in events:
        slug = e['slug']
        if _event_dt(e) >= now:
            # Upcoming event whose variants were NOT rebuilt this run (no longer
            # indexable): its old folders still carry a previous template with a
            # broken script path. Point them at the live event page.
            if fresh is None or slug in fresh:
                continue
            for k in VARIANT_KINDS + ('when',):
                d = os.path.join(out, 'when-is', slug) if k == 'when' else os.path.join(out, slug, k)
                idx = os.path.join(d, 'index.html')
                if os.path.exists(idx):
                    open(idx, 'w').write(stub(f'{SITE}/{slug}/'))
                    n += 1
            continue
        target_slug = nxt.get(_base(slug), slug)
        paths = [(os.path.join(out, slug, k), k, f'{target_slug}/{k}') for k in VARIANT_KINDS]
        paths.append((os.path.join(out, 'when-is', slug), 'when', f'when-is/{target_slug}'))
        for d, k, tgt in paths:
            idx = os.path.join(d, 'index.html')
            if not os.path.exists(idx):
                continue
            if target_slug != slug and os.path.exists(os.path.join(out, tgt, 'index.html')):
                url = f'{SITE}/{tgt}/'
            else:
                url = f'{SITE}/{target_slug}/'
            open(idx, 'w').write(stub(url))
            n += 1
    print(f'stale variant redirects: {n} stub pages written')
    return n


if __name__ == '__main__':
    write_consolidated_stubs()
    write_stubs()
    write_stale_variant_stubs()
