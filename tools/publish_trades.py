#!/usr/bin/env python3
"""Write a receipt for every closed trade and every opened trade that has none yet, add new code fingerprint lists, then
commit and push them. Standard library only.

    python3 tools/publish_trades.py <strategies.json> [--codes <folder>] [--commit] [--push]

<strategies.json> is the list of strategies the website publishes. For every strategy it carries the last 8 closed
trades, lt: [opened, closed, result in percent, side (1 long, -1 short)], and the open positions, op: [opened, side]. Each
trade that closed on START or later gets a receipt in trades/, and each trade that opened on START or later gets an entry
receipt in entries/ (12 Dec 2026), under the name, market and bar size the website shows. An entry receipt holds the
same five values the trade's closing receipt carries later: strategy, market, bar, side and opened.

--codes is a folder with the website's code-fingerprints-YYYY-MM-DD.json lists. A list that is not here yet is copied,
byte for byte, to code/YYYY-MM-DD.json.

Nothing is ever rewritten. A receipt or a list that is here stands. If a trade later comes back with a different result,
its first receipt stays and the difference is reported.
"""
import argparse
import datetime
import glob
import json
import os
import re
import shutil
import subprocess
import sys
from decimal import Decimal, ROUND_HALF_UP

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import receipt_hash, slug  # noqa: E402

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
START = '2026-12-12'   # the first day of the record: trades that closed before it have no receipt
NAME, EMAIL = 'ProRealAlgos', '368299612+prorealalgos-receipts@users.noreply.github.com'   # github.com/prorealalgos-receipts
WHEN = re.compile(r'^\d{4}-\d\d-\d\d(T\d\d:\d\d(:\d\d)?)?$')


def fixed2(v):
    """A number as text with two decimals, rounded the way JavaScript's toFixed(2) does it, so the website and this tool
    write the same text: the exact value of the number, halves away from zero, and no minus sign on zero."""
    v = float(v)
    if v == 0:
        v = 0.0
    return str(Decimal(v).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))


def receipt_of(x, t):
    return {'strategy': x['n'], 'market': x['m'], 'bar': x.get('b') or '', 'side': 'Long' if t[3] > 0 else 'Short',
            'opened': t[0], 'closed': t[1], 'result_pct': fixed2(t[2])}


def entry_of(x, o):
    return {'strategy': x['n'], 'market': x['m'], 'bar': x.get('b') or '', 'side': 'Long' if o[1] > 0 else 'Short', 'opened': o[0]}


def ident(r, h, when='closed'):
    return re.sub(r'[^0-9T]', '', r[when]) + '-' + slug(r['strategy']) + '-' + slug(r['market']) + '-' + h[:8]


def key(r):
    return (r['strategy'], r['market'], r['bar'], r['side'], r['opened'], r['closed'])


def strategies_of(catalog):
    """The strategies of the catalog's groups (not the beta list), each with its public name and market."""
    for group in (catalog.get('groups') or {}).values():
        for x in group or []:
            if isinstance(x, dict) and isinstance(x.get('n'), str) and x['n'].strip() and isinstance(x.get('m'), str):
                yield x


def opens_of(catalog):
    """Every open position in the published list, as (strategy, [opened, side])."""
    return [(x, o) for x in strategies_of(catalog) for o in (x.get('op') or [])
            if isinstance(o, list) and len(o) >= 2 and isinstance(o[0], str) and WHEN.match(o[0]) and not isinstance(o[1], bool) and o[1] in (1, -1)]


def trades_of(catalog):
    """Every closed trade in the published list, as (strategy, trade). Only the strategies of the catalog's groups."""
    return [(x, t) for x in strategies_of(catalog) for t in (x.get('lt') or [])
            if isinstance(t, list) and len(t) >= 4 and isinstance(t[0], str) and isinstance(t[1], str)
            and WHEN.match(t[0]) and WHEN.match(t[1]) and isinstance(t[2], (int, float))
            and not isinstance(t[2], bool) and not isinstance(t[3], bool) and t[3] in (1, -1)]


def git(*args, raw=False):
    env = dict(os.environ, GIT_TERMINAL_PROMPT='0',
               GIT_SSH_COMMAND=os.environ.get('GIT_SSH_COMMAND') or 'ssh -o BatchMode=yes -o ConnectTimeout=20')
    p = subprocess.run(('git', '-C', HERE, '-c', 'user.name=' + NAME, '-c', 'user.email=' + EMAIL) + args,
                       capture_output=True, text=True, env=env, timeout=180)
    if p.returncode:
        lines = (p.stderr or p.stdout).strip().splitlines() or ['failed']
        why = [ln for ln in lines if re.search(r'fatal|error|denied|could not|rejected', ln, re.I)] or lines[-1:]
        raise RuntimeError('git %s: %s' % (args[0], why[0].strip()[:200]))
    return p.stdout if raw else p.stdout.strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('strategies')
    ap.add_argument('--codes')
    ap.add_argument('--commit', action='store_true')
    ap.add_argument('--push', action='store_true')
    ap.add_argument('--start', default=START, help=argparse.SUPPRESS)   # for tests only
    a = ap.parse_args()
    now = datetime.datetime.now(datetime.timezone.utc)
    stamp = now.strftime('%Y-%m-%dT%H:%M:%SZ')
    late = (now + datetime.timedelta(days=2)).strftime('%Y-%m-%d')
    added, notes = [], []

    # the code lists
    lists = 0
    if a.codes:
        for src in sorted(glob.glob(os.path.join(a.codes, 'code-fingerprints-*.json'))):
            m = re.search(r'code-fingerprints-(\d{4}-\d\d-\d\d)\.json$', src)
            if not m:
                continue
            with open(src, 'rb') as fh:
                data = fh.read()
            try:
                d = json.loads(data.decode('utf-8'))
                assert d.get('date') == m.group(1) and d.get('root') and (d.get('leaves') or d.get('list'))
            except Exception:
                notes.append('left out %s: not a whole fingerprint list' % os.path.basename(src))
                continue
            dst = os.path.join(HERE, 'code', m.group(1) + '.json')
            if os.path.exists(dst):
                with open(dst, 'rb') as fh:
                    if fh.read() != data:
                        notes.append('kept code/%s.json as recorded: the website has a different list under that date' % m.group(1))
                continue
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(src, dst)
            added.append(os.path.relpath(dst, HERE))
            lists += 1

    # the receipts
    with open(a.strategies, encoding='utf-8') as fh:
        catalog = json.load(fh)
    known = {}
    for p in glob.glob(os.path.join(HERE, 'trades', '*', '*.json')):
        try:
            with open(p, encoding='utf-8') as fh:
                f = json.load(fh)
            known[key(f['receipt'])] = f['hash']
        except Exception:
            notes.append('could not read %s' % os.path.relpath(p, HERE))
    receipts = 0
    for x, t in trades_of(catalog):
        r = receipt_of(x, t)
        if r['closed'][:10] < a.start or r['closed'][:10] > late:
            continue
        h = receipt_hash(r)
        k = key(r)
        if k in known:
            if known[k] != h:
                notes.append('kept the first receipt of %s, %s, closed %s: the result is now %s%%' % (r['strategy'], r['market'], r['closed'], r['result_pct']))
            continue
        i = ident(r, h)
        path = os.path.join(HERE, 'trades', r['closed'][:7], i + '.json')
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as fh:
            json.dump({'schema': 'trade-receipt/1', 'id': i, 'recorded_at': stamp, 'hash_algorithm': 'sha256',
                       'leaf_format': 'sha256(receipt as JSON: keys sorted, no spaces, UTF-8, no trailing newline)',
                       'hash': h, 'receipt': r}, fh, indent=1, ensure_ascii=False)
            fh.write('\n')
        known[k] = h
        added.append(os.path.relpath(path, HERE))
        receipts += 1

    # the entry receipts (12 Dec 2026): a trade that opened on START or later, once, never rewritten
    entries = 0
    for x, o in opens_of(catalog):
        e = entry_of(x, o)
        if e['opened'][:10] < a.start or e['opened'][:10] > late:
            continue
        h = receipt_hash(e)
        i = ident(e, h, 'opened')
        path = os.path.join(HERE, 'entries', e['opened'][:7], i + '.json')
        if os.path.exists(path):
            continue
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as fh:
            json.dump({'schema': 'trade-entry/1', 'id': i, 'recorded_at': stamp, 'hash_algorithm': 'sha256',
                       'leaf_format': 'sha256(receipt as JSON: keys sorted, no spaces, UTF-8, no trailing newline)',
                       'hash': h, 'receipt': e}, fh, indent=1, ensure_ascii=False)
            fh.write('\n')
        entries += 1

    def told(nr, nl, ne=0):
        msg = []
        if nr:
            msg.append('%d closed trade%s' % (nr, '' if nr == 1 else 's'))
        if ne:
            msg.append('%d opened trade%s' % (ne, '' if ne == 1 else 's'))
        if nl:
            msg.append('%d code list%s' % (nl, '' if nl == 1 else 's'))
        return ' and '.join(msg) or 'nothing new'

    done = told(receipts, lists, entries)
    if a.commit or a.push:
        # Everything new under trades/ and code/ goes in, also what an earlier run wrote but could not commit. A file that
        # is already in the record and now differs is never committed: what was recorded first stands.
        # The README and the tools, when they changed here: their own commit, before the records
        tools = ['README.md', '.gitignore', 'tools/common.py', 'tools/verify.py', 'tools/publish_trades.py']
        upd = [ln[3:] for ln in git('status', '--porcelain', '--', *tools, raw=True).splitlines() if ln.strip() and ln[3:] in tools]
        if upd:
            git('add', '--', *upd)
            git('commit', '-q', '-m', 'README and tools updated')
            notes.append('committed the updated ' + ', '.join(upd))
        st = [ln for ln in git('status', '--porcelain', '--untracked-files=all', '--', 'trades', 'entries', 'code', raw=True).splitlines() if ln.strip()]
        ok = re.compile(r'^((trades|entries)/\d{4}-\d\d/\d{8}(T\d{4,6})?-[0-9a-z-]+-[0-9a-f]{8}\.json|code/\d{4}-\d\d-\d\d\.json)$')
        new = []
        for ln in st:
            f = ln[3:]
            if not ln.startswith('?? '):
                notes.append('left out %s: it differs from what was recorded' % f)
            elif not ok.match(f):
                notes.append('left out %s: not a receipt or a code list' % f)
            else:
                new.append(f)
        if new:
            done = told(sum(f.startswith('trades/') for f in new), sum(f.startswith('code/') for f in new), sum(f.startswith('entries/') for f in new))
            git('add', '--', *new)
            git('commit', '-q', '-m', '%s, recorded %s' % (done[0].upper() + done[1:], stamp[:10]))
            done += ', committed'
    for n in notes:
        print(n)
    if a.push:
        try:
            ahead = int(git('rev-list', '--count', '@{u}..HEAD') or 0)
        except RuntimeError:
            ahead = -1   # no upstream yet
        if ahead:
            git('push', '-q', *(['-u', 'origin', 'HEAD:main'] if ahead < 0 else []))
            done += ', pushed'
    print('record: ' + done)


if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        print('record: stopped, %s' % str(e)[:300])
        sys.exit(1)
