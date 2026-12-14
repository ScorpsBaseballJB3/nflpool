#!/usr/bin/env python3
"""Auto-grade the pool sheet as games go final (runs on GitHub Actions every 15 min in game windows).
Reads data/week.json (week + kickoff times) and data/games.csv, pulls ESPN's scoreboard, and for every
game on this week's sheet that is FINAL and still ungraded it writes the score, 'fav covered'/'dog covered',
Stella's right/wrong, and Brooks's right/wrong ONLY if his picks are logged (week.json logged.BROOKS).
"""
import csv, json, sys, urllib.request
from datetime import datetime, timezone, timedelta

AL = {'WSH': 'WAS', 'LAR': 'LA', 'JAC': 'JAX'}
nab = lambda a: AL.get(a, a)
ET = timezone(timedelta(hours=-5))

W = json.load(open('data/week.json'))
wk = str(W['week'])
kicks = [datetime.fromisoformat(k.replace('Z', '+00:00')) for k in (W.get('kick') or {}).values() if k]
if not kicks:
    print('no kick times'); sys.exit(0)
d0, d1 = min(kicks).astimezone(ET).strftime('%Y%m%d'), max(kicks).astimezone(ET).strftime('%Y%m%d')
B = 'https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard'
ev = None
for url in (f'{B}?seasontype=2&week={wk}', f'{B}?dates={d0}-{d1}', B):
    try:
        ev = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30))['events']; break
    except Exception as x:
        print('ESPN try failed', url, x)
if ev is None:
    sys.exit(0)

finals = {}
for e in ev:
    c = e['competitions'][0]
    if not c['status']['type'].get('completed'):
        continue
    t = {nab(x['team']['abbreviation']): int(x['score']) for x in c['competitors']}
    finals[frozenset(t)] = t

rows = list(csv.DictReader(open('data/games.csv')))
hdr = list(rows[0].keys())
logged_b = bool((W.get('logged') or {}).get('BROOKS'))
graded = []
for r in rows:
    if r['week'] != wk or r['result'] in ('fav covered', 'dog covered'):
        continue
    t = finals.get(frozenset({r['favorite'], r['underdog']}))
    if not t:
        continue
    f, d = t[r['favorite']], t[r['underdog']]
    side = 'fav' if f - d > float(r['pool_line']) else 'dog'
    r.update(result=f'{side} covered', fav_score=str(f), dog_score=str(d))
    if r.get('stella_pick'):
        r['stella_correct'] = 'Y' if r['stella_pick'] == side else 'N'
    if logged_b and r.get('brooks_pick'):
        r['brooks_correct'] = 'Y' if r['brooks_pick'] == side else 'N'
    graded.append(f"#{r['fav_num']} {r['favorite']} {f}-{d} {r['underdog']} -> {side}")

if graded:
    w = csv.DictWriter(open('data/games.csv', 'w', newline=''), fieldnames=hdr, lineterminator='\n')
    w.writeheader(); w.writerows(rows)
    W['updated'] = datetime.now(ET).strftime('%a %b %-d, %-I:%M %p') + ' (auto-graded)'
    json.dump(W, open('data/week.json', 'w'), ensure_ascii=False, indent=1)
print('\n'.join(graded) or 'nothing new final')
