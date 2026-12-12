"""Shared by the ledger tools: the two fingerprint rules. Standard library only."""
import hashlib
import json
import re


def canonical(receipt):
    """A receipt as the exact bytes that are hashed: keys sorted, no spaces, UTF-8, no trailing newline."""
    return json.dumps(receipt, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode('utf-8')


def receipt_hash(receipt):
    return hashlib.sha256(canonical(receipt)).hexdigest()


def normalise(data):
    """Source code as the exact bytes that are hashed.

    The same file can reach a reader with different line endings or a byte-order mark, so those are evened out first:
    decoded as UTF-8 (or UTF-16 when it carries that mark), CRLF and CR become LF, spaces and tabs at line ends are
    dropped, blank lines at the end are dropped, and the text ends with one LF. A file that is not text is hashed as it is.
    """
    text = None
    if data[:2] in (b'\xff\xfe', b'\xfe\xff'):
        try:
            text = data.decode('utf-16')
        except UnicodeDecodeError:
            text = None
    if text is None:
        try:
            text = data.decode('utf-8-sig')
        except UnicodeDecodeError:
            return data
    lines = [ln.rstrip(' \t') for ln in text.replace('\r\n', '\n').replace('\r', '\n').split('\n')]
    while lines and lines[-1] == '':
        lines.pop()
    return ('\n'.join(lines) + '\n').encode('utf-8')


def code_hash(data):
    return hashlib.sha256(normalise(data)).hexdigest()


def root_of(leaves):
    """One fingerprint for a whole list: SHA-256 of the sorted fingerprints, one per line."""
    return hashlib.sha256(('\n'.join(sorted(leaves)) + '\n').encode('ascii')).hexdigest()


def slug(s):
    """A name in a file name: lower case, every run of other characters one hyphen."""
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')
