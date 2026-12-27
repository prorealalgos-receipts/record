#!/usr/bin/env python3
"""Check a record against this ledger. Standard library only.

    python3 tools/verify.py trade trades/2026-12/<id>.json        does the receipt match its fingerprint?
    python3 tools/verify.py trades                                 the same for every receipt
    python3 tools/verify.py entry entries/2026-12/<id>.json       does the entry receipt (or commitment) match?
    python3 tools/verify.py entries                                every entry receipt and commitment, and which have closed

Since 26 December 2026 a trade's entry is published only as a commitment: a salted hash, with nothing that names the
trade. The entry itself and its salt follow in the trade's closing receipt (entry_commitment) after the exit.
    python3 tools/verify.py code <your file> [code/<date>.json]    is this exact file among the fingerprints?
    python3 tools/verify.py list code/<date>.json                  does the list match its root?

The date a record was published is the date of its commit:  git log --follow --format=%aI -- <file> | tail -1
"""
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import code_hash, receipt_hash, root_of  # noqa: E402

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def leaves_of(d):
    """The fingerprints of a list: "leaves" in the lists of 27 November 2026, "list" (each with its file name) since 3 December."""
    return d.get('leaves') or [e['sha256'] for e in d.get('list') or []]


def closing_of(cid):
    """The closing receipt that reveals the entry of commitment cid, or None while the trade is open."""
    for f in glob.glob(os.path.join(HERE, 'trades', '*', '*.json')):
        with open(f, encoding='utf-8') as fh:
            d = json.load(fh)
        if (d.get('entry_commitment') or {}).get('id') == cid:
            return d
    return None


def trade(path):
    with open(path, encoding='utf-8') as fh:
        a = json.load(fh)
    if a.get('schema') == 'trade-entry-commitment/1':   # an entry commitment: checked against the closing receipt
        d = closing_of(a['id'])
        if not d:
            print('OPEN ' + os.path.relpath(path, HERE) + ' (a commitment: the entry and its salt follow after the exit)')
            return True
        c = d['entry_commitment']
        ok = receipt_hash(dict(c['entry'], salt=c['salt'])) == a['hash'] == c['hash']
        print(('OK   ' if ok else 'FAIL ') + os.path.relpath(path, HERE) + ' (revealed by ' + d['id'] + ')')
        return ok
    ok = receipt_hash(a['receipt']) == a['hash']
    c = a.get('entry_commitment')
    if c:   # a closing receipt that reveals its entry commitment
        try:
            with open(os.path.join(HERE, c['path']), encoding='utf-8') as fh:
                committed = json.load(fh)['hash']
        except Exception:
            committed = None
        ok = ok and receipt_hash(dict(c['entry'], salt=c['salt'])) == c['hash'] == committed
    print(('OK   ' if ok else 'FAIL ') + os.path.relpath(path, HERE))
    return ok


def main():
    v = sys.argv[1:]
    if not v:
        sys.exit(__doc__)
    if v[0] == 'trade' and len(v) == 2:
        sys.exit(0 if trade(v[1]) else 1)
    if v[0] == 'entry' and len(v) == 2:
        sys.exit(0 if trade(v[1]) else 1)
    if v[0] == 'entries':
        files = sorted(glob.glob(os.path.join(HERE, 'entries', '*', '*.json')))
        bad = [f for f in files if not trade(f)]
        # an entry and the closing receipt of the same trade carry the same strategy, market, bar, side and opened
        five = lambda r: (r['strategy'], r['market'], r['bar'], r['side'], r['opened'])
        closed = set()
        for f in glob.glob(os.path.join(HERE, 'trades', '*', '*.json')):
            with open(f, encoding='utf-8') as fh:
                closed.add(five(json.load(fh)['receipt']))
        n = 0
        for f in files:
            with open(f, encoding='utf-8') as fh:
                e = json.load(fh)
            n += (five(e['receipt']) in closed) if 'receipt' in e else bool(closing_of(e['id']))
        print('%d entry receipts, %d do not match; %d of them have closed since, with a closing receipt' % (len(files), len(bad), n))
        sys.exit(1 if bad else 0)
    if v[0] == 'trades':
        files = sorted(glob.glob(os.path.join(HERE, 'trades', '*', '*.json')))
        bad = [f for f in files if not trade(f)]
        print('%d receipts, %d do not match' % (len(files), len(bad)))
        sys.exit(1 if bad else 0)
    if v[0] == 'code' and len(v) in (2, 3):
        with open(v[1], 'rb') as fh:
            h = code_hash(fh.read())
        lists = [v[2]] if len(v) == 3 else sorted(glob.glob(os.path.join(HERE, 'code', '*.json')))
        found = []
        for p in lists:
            with open(p, encoding='utf-8') as fh:
                d = json.load(fh)
            names = [e['file'] for e in d.get('list') or [] if e.get('sha256') == h]
            if h in leaves_of(d):
                found.append(os.path.basename(p)[:-5] + (' (as ' + ', '.join(names) + ')' if names else ''))
        print('fingerprint', h)
        print('in the lists of: ' + '; '.join(found) if found else 'not in any list: this is not a file we fingerprinted, or it was changed')
        sys.exit(0 if found else 1)
    if v[0] == 'list' and len(v) == 2:
        with open(v[1], encoding='utf-8') as fh:
            d = json.load(fh)
        leaves = leaves_of(d)
        ok = root_of(leaves) == d['root'] and len(leaves) == d['files']
        print('OK' if ok else 'FAIL', d['files'], 'fingerprints, root', d['root'])
        sys.exit(0 if ok else 1)
    sys.exit(__doc__)


if __name__ == '__main__':
    main()
