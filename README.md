# ProRealAlgos: the public record

Two things are kept here, and nothing is changed after it is added.

| Folder | What is in it |
|---|---|
| `code/` | Fingerprints of the strategy files, one list per date. The code itself is not here. |
| `trades/` | A receipt for every closed trade of the strategies, from 12 December 2026 on, kept by month. |
| `entries/` | For every trade when it opens: from 12 to 26 December 2026 a receipt of the entry; since 26 December 2026 only a commitment, a salted hash that names nothing. The entry and its salt are published in the trade's closing receipt after the exit (`entry_commitment`), so a trade is shown only after it has closed. Kept by month. |

The website shows the same record at [prorealalgos.com/record](https://www.prorealalgos.com/record/) and every
receipt at [prorealalgos.com/tradereceipts](https://www.prorealalgos.com/tradereceipts/).

## What this shows, and what it does not

- **It shows when something was recorded, and that it has not changed since.** A fingerprint list fixes the code as it
  stood on its date: change one character in one file and its fingerprint no longer matches. A receipt fixes a trade
  within a day of its close.
- **It does not show that anyone traded.** The trades are simulated: each strategy's rules run on new market data,
  after spread and commission, closed trades only. They are not live results. The process is automatic, so delays
  and errors can occur.
- **It is not advice.** Nothing here is a recommendation or a forecast. Past results do not predict future ones.

## Where the receipts come from

The website publishes the last eight closed trades of every strategy, and the trades it has open. Twice a day, each of
those trades that closed on 12 December 2026 or later and has no receipt yet gets one, and so does each trade that
opened on 12 December 2026 or later and has no entry receipt yet. The new receipts are committed here. A receipt is
never rewritten: if a trade later comes back with a different result, its first receipt stands.

## Entry receipts

An entry receipt is written while the trade is still open. It holds five values: `strategy`, `market`, `bar`, `side`
and `opened`. When the trade closes, its closing receipt in `trades/` carries the same five values, so the two can be
matched, and the entry receipt's commit date shows that the trade was on record before its result was known. A trade
that opens and closes between two runs has no entry receipt, only its closing receipt. An entry receipt is a record of a
simulated trade, not a signal and not a recommendation to trade.

```
python3 tools/verify.py entry entries/2026-12/<id>.json
python3 tools/verify.py entries         # every entry receipt, and which have closed
```

## Check a receipt

```
python3 tools/verify.py trade trades/2026-12/<id>.json
python3 tools/verify.py trades          # every receipt
```

By hand: the fingerprint is the SHA-256 of the `receipt` object written as JSON with its keys sorted, no spaces,
UTF-8 and no newline at the end. Numbers in a receipt are text (`"0.46"`), so every tool writes them the same way.

```
jq -cjS .receipt trades/2026-12/<id>.json | sha256sum      # compare with the "hash" field
```

## Fields of a receipt

`strategy` (the name the website shows), `market`, `bar` (the bar size), `side` (Long or Short), `opened` and
`closed` (when the trade opened and closed) and `result_pct` (the trade's result in percent, after spread and
commission, as the website shows it). An entry receipt has the first five.

## Check a code file

If you hold one of the strategy files, you can check that it is a file that was fingerprinted:

```
python3 tools/verify.py code your-strategy-file.py
```

It answers with the dates of every list the file is in, and the name it has in that list. Before hashing, line endings
are evened out (LF), spaces and tabs at line ends are dropped and the text ends with one line break, so a file that
travelled through email or another operating system still matches. Anything else that differs, does not.

```
python3 tools/verify.py list code/<date>.json      # the list against its own root
```

When the files change, a new dated list is added and the earlier lists stay as they are. Each fingerprint is named by
its file.

## When was it recorded?

```
git log --follow --format=%aI -- <file> | tail -1
```

That date is written by the computer that made the commit. The time GitHub received it is GitHub's own and shows on
the repository's Activity page; the two should be minutes apart. `recorded_at` in a receipt is the same moment as our
computer saw it.

The code lists dated before this repository's first commit were added in that commit, so for those lists the date in
the file is our own statement.
