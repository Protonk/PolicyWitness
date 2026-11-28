"""Project the client reply retention maximum from the Swift client's declaration.

`PWRunnerTransportLimits.runnerReplyBytes`, one decimal integer literal, owns
the value. Refresh writes it into the controller's `REPLY_CAPTURE_BYTES`, the
independent reader's `REPLY_BYTES` and the `value` of the
`client_reply_retention` manifest row. Check compares those copies and writes
nothing; the limits generator runs it in every mode, so a stale copy names
`make refresh` before the build compiles or signs anything.
"""
import argparse
import json
from pathlib import Path
import re

SWIFT = 'runner/Sources/PWRunnerCore/PWRunnerTransport.swift'
RUST = 'controller/src/runner_client.rs'
PYTHON = 'tests/lib/runner_client_capture.py'
MANIFEST = 'docs/limits.json'
ROW = 'client_reply_retention'
CHECK_INPUTS = (SWIFT, RUST, PYTHON, MANIFEST, 'docs/reply_retention.py')
# The porcelain writer frames retained host bytes with a 32-bit length.
LARGEST = 2**32 - 1
DECLARATION = (r'^[ \t]*(?:(?:public|internal|fileprivate|private)[ \t]+)?static[ \t]+(let|var)[ \t]+'
               r'runnerReplyBytes\b([^\n]*)$')


def maximum(source):
    """The value of the one `runnerReplyBytes` declaration in `PWRunnerTransportLimits`."""
    body = re.search(r'^enum PWRunnerTransportLimits \{\n(.*?)^\}', source, re.M | re.S)
    everywhere = re.findall(DECLARATION, source, re.M)
    inside = re.search(DECLARATION, body[1], re.M) if body else None
    if not inside:
        raise ValueError(f'{SWIFT} has no declaration of PWRunnerTransportLimits.runnerReplyBytes')
    if len(everywhere) != 1:
        raise ValueError(f'{SWIFT} has {len(everywhere)} declarations of runnerReplyBytes; expected one')
    keyword, rest = inside.groups()
    # Swift permits an infix operator on the next line, even after a comment.
    # Read up to the next member or the end of this constants enum.
    following = re.sub(r'//[^\n]*', '', body[1][inside.end():]).lstrip()
    next_member = re.match(r'(?:(?:public|internal|fileprivate|private)\s+)?static\s+', following)
    literal = re.fullmatch(r'[ \t]*(?::[ \t]*Int[ \t]*)?=[ \t]*([0-9][0-9_]*)[ \t]*', rest)
    if keyword != 'let' or not literal or (following and not next_member):
        raise ValueError('PWRunnerTransportLimits.runnerReplyBytes must be a static let of one decimal integer '
                         f'literal; found `{keyword} runnerReplyBytes{rest}`')
    value = int(literal[1].replace('_', ''))
    if not 1 <= value <= LARGEST:
        raise ValueError(f'PWRunnerTransportLimits.runnerReplyBytes is {value:,}; a retained byte count must be 1 through {LARGEST:,}')
    return value


def replace_value(text, name, pattern, value):
    matches = list(re.finditer(pattern, text, re.M))
    if len(matches) != 1:
        raise ValueError(f'{name}: expected one projection matching {pattern}')
    start, end = matches[0].span(1)
    return text[:start] + value + text[end:]


def projections(root):
    value = maximum((root / SWIFT).read_text())
    manifest_text = (root / MANIFEST).read_text()
    manifest = json.loads(manifest_text)
    rows = [row for row in manifest['limits'] if row['id'] == ROW]
    if len(rows) != 1:
        raise ValueError(f'{MANIFEST}: expected one {ROW} row')
    if type(rows[0]['value']) is not int or rows[0]['value'] != value:
        rows[0]['value'] = value
        manifest_text = json.dumps(manifest, indent=2, ensure_ascii=False) + '\n'
    return {
        RUST: replace_value((root / RUST).read_text(), RUST,
                            r'^pub\(crate\) const REPLY_CAPTURE_BYTES: usize = ([0-9_]+);$', f'{value:_}'),
        PYTHON: replace_value((root / PYTHON).read_text(), PYTHON, r'^REPLY_BYTES = ([0-9_]+)$', f'{value:_}'),
        MANIFEST: manifest_text,
    }


def check(root):
    stale = [name for name, expected in projections(root).items() if (root / name).read_text() != expected]
    if stale:
        raise ValueError(f'stale client reply retention in {", ".join(stale)}; run make refresh')


def refresh(root):
    for name, after in projections(root).items():
        path = root / name
        if path.read_text() != after:
            path.write_text(after)
            print(f'wrote {name}', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='compare the copies; write nothing')
    args = parser.parse_args()
    try:
        (check if args.check else refresh)(Path(__file__).resolve().parents[1])
    except (ValueError, OSError) as error:
        parser.exit(1, f'reply retention: {error}\n')
