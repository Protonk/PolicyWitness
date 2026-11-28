"""Project the two omitted --timeout-ms operands from Timeout::default_ms."""
import argparse
import json
from pathlib import Path
import re

from policy_source import replace_value

RUST = 'controller/src/interface/run_args.rs'
SWIFT = 'runner/Sources/PWRunnerCore/PWRunnerAPI.swift'
MANIFEST = 'docs/limits.json'
CASES = 'controller/integration/interface_cases.json'
CHECK_INPUTS = (RUST, SWIFT, MANIFEST, CASES, 'docs/cli_timeouts.py', 'docs/policy_source.py')


def defaults(source):
    # Read the entire match. An expression continued on another line must
    # never be mistaken for its first literal.
    impls = re.findall(r'^impl Timeout \{\n(.*?)^\}', source, re.S | re.M)
    if len(impls) != 1:
        raise ValueError(f'{RUST}: expected one impl Timeout')
    bodies = re.findall(r'^    pub const fn default_ms\(self\) -> u64\s*\{\s*match self\s*\{([^{}]*)\}\s*\}', impls[0], re.M)
    if len(bodies) != 1:
        raise ValueError(f'{RUST}: expected one Timeout::default_ms match')
    arms = {}
    for arm in bodies[0].strip().removesuffix(',').split(','):
        literal = re.fullmatch(r'\s*Self::(Run|Verify)\s*=>\s*([0-9][0-9_]*)\s*', arm)
        if not literal or literal[1] in arms:
            raise ValueError('Timeout::default_ms requires one decimal literal each for Run and Verify')
        value = int(literal[2].replace('_', ''))
        if not 1 <= value <= 2**63 - 1:
            raise ValueError('default timeout must be a positive millisecond count representable by the Swift client')
        arms[literal[1]] = value
    if arms.keys() != {'Run', 'Verify'}:
        raise ValueError('Timeout::default_ms requires both Run and Verify')
    return arms


def corpus(text, values):
    # Parse each case independently so only the digits of the four authored
    # expectations change. Preserve their wording and all other JSON bytes.
    cases = json.loads(text)['cases']
    decoder = json.JSONDecoder()
    position = re.search(r'"cases"\s*:\s*\[', text).end()
    separator = re.compile(r'[\s,]*')
    expected = {'help.run': values['Run'], 'help.runner': values['Verify'],
                'run.no_arguments': values['Run'], 'test_input.run.no_arguments': values['Run']}
    edits = []
    for case in cases:
        start = separator.match(text, position).end()
        _, position = decoder.raw_decode(text, start)
        name = case['id']
        if name not in expected:
            continue
        if name.startswith('help.'):
            pattern = r'--timeout-ms <n>\\n +default ([0-9]+) ms\\n'
        else:
            pattern = r'"/data/timeout_ms"\s*:\s*([0-9]+)(?=\s*[,}])'
        edits.append((start, position, replace_value(text[start:position], pattern, expected.pop(name))))
    if expected or len({case['id'] for case in cases}) != len(cases):
        raise ValueError(f'{CASES}: expected unique timeout cases, missing {sorted(expected)}')
    for start, end, updated in reversed(edits):
        text = text[:start] + updated + text[end:]
    return text


def projections(root):
    values = defaults((root / RUST).read_text())
    manifest_text = (root / MANIFEST).read_text()
    manifest = json.loads(manifest_text)
    changed = False
    for name, command in [('client_rpc_wait', 'Run'), ('runner_verify_wait', 'Verify')]:
        row, = [row for row in manifest['limits'] if row['id'] == name]
        if type(row['value']) is not int or row['value'] != values[command]:
            row['value'] = values[command]
            changed = True
    return {
        MANIFEST: json.dumps(manifest, indent=2, ensure_ascii=False) + '\n' if changed else manifest_text,
        SWIFT: replace_value((root / SWIFT).read_text(),
                             r'^    static let defaultClientTimeoutMs = ([0-9_]+)$(?=\s*(?://[^\n]*\n\s*)*(?:static |\}))',
                             f"{values['Run']:_}"),
        CASES: corpus((root / CASES).read_text(), values),
    }


def project(root, *, write):
    outputs = projections(root)
    stale = [name for name, value in outputs.items() if (root / name).read_text() != value]
    if stale and not write:
        raise ValueError(f'stale CLI timeout defaults in {", ".join(stale)}; run make refresh')
    for name in stale:
        (root / name).write_text(outputs[name])
        print(f'wrote {name}', flush=True)


def check(root):
    project(root, write=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    try:
        project(Path(__file__).resolve().parents[1], write=not args.check)
    except (ValueError, KeyError, OSError) as error:
        parser.exit(1, f'CLI timeouts: {error}\n')
