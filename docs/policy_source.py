"""Project the worker ABI payload maximum. Only refresh harvests the C layout."""
import argparse
import difflib
import json
from pathlib import Path
import re
import subprocess
import tempfile

HEADER = 'controller/tools/pw_probe_runner/pw_probe_runner_abi.h'
SWIFT = 'runner/Sources/PWRunnerCore/PWRunnerLifecycleEvidence.swift'
RUST = 'controller/src/porcelain_admission.rs'
MANIFEST = 'docs/limits.json'
GOLDEN = 'tests/fixtures/contract/abi_layout.txt'
PRINTER = 'tests/suites/runner_abi_layout/printer.c'
CHECK_INPUTS = (HEADER, SWIFT, RUST, MANIFEST, GOLDEN, 'docs/policy_source.py')


def maximum(header):
    definitions = re.findall(r'^\s*#\s*define[ \t]+PW_POLICY_SOURCE_MAX_BYTES\b([^\n]*)', header, re.M)
    if len(definitions) != 1:
        raise ValueError('expected one definition of PW_POLICY_SOURCE_MAX_BYTES')
    literal = re.fullmatch(r'[ \t]+(0|[1-9][0-9]*)[uU][ \t]*', definitions[0])
    # Both the payload and its NUL-inclusive capacity are uint32_t.
    if not literal or int(literal[1]) >= 2**32 - 1:
        raise ValueError('PW_POLICY_SOURCE_MAX_BYTES requires a representable unsigned decimal payload and capacity')
    return int(literal[1])


def replace_value(text, pattern, value):
    matches = list(re.finditer(pattern, text, re.M))
    if len(matches) != 1:
        raise ValueError(f'expected one projection matching {pattern}')
    start, end = matches[0].span(1)
    return text[:start] + str(value) + text[end:]


def projections(root):
    value = maximum((root / HEADER).read_text())
    manifest_text = (root / MANIFEST).read_text()
    manifest = json.loads(manifest_text)
    row, = [r for r in manifest['limits'] if r['id'] == 'policy_source']
    if type(row['value']) is not int or row['value'] != value:
        row['value'] = value
        manifest_text = json.dumps(manifest, indent=2, ensure_ascii=False) + '\n'
    return {
        SWIFT: replace_value((root / SWIFT).read_text(), r'^let policySourceMaxBytes: Int = ([0-9_]+)$', f'{value:_}'),
        RUST: replace_value((root / RUST).read_text(), r'^const POLICY_SOURCE_MAX_BYTES: i64 = ([0-9_]+);$', f'{value:_}'),
        MANIFEST: manifest_text,
        GOLDEN: replace_value((root / GOLDEN).read_text(), r'^PW_SHM_POLICY_BYTES=([0-9]+)$', value + 1),
    }


def check(root):
    outputs = projections(root)
    stale = [name for name, expected in outputs.items() if (root / name).read_text() != expected]
    if stale:
        raise ValueError(f'stale policy source capacity in {", ".join(stale)}; run make refresh')


def refresh(root):
    outputs = projections(root)
    with tempfile.TemporaryDirectory(prefix='pw-abi-') as tmp:
        exe = Path(tmp) / 'printer'
        subprocess.run(['/usr/bin/xcrun', '--sdk', 'macosx', 'clang', '-std=c11',
                        '-I', (root / HEADER).parent, root / PRINTER, '-o', exe], check=True)
        lines = subprocess.check_output([exe], text=True).splitlines(keepends=True)
    harvest = ''.join(line for line in lines if not line.startswith('PW_WORKER_ABI_IDENTITY='))
    if harvest != outputs[GOLDEN]:
        diff = difflib.unified_diff(outputs[GOLDEN].splitlines(True), harvest.splitlines(True),
                                    fromfile='expected layout', tofile='compiled layout')
        raise ValueError('ABI layout needs separate review:\n' + ''.join(diff))
    outputs[GOLDEN] = harvest
    for name, after in outputs.items():
        path = root / name
        if path.read_text() != after:
            path.write_text(after)
            print(f'wrote {name}', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    try:
        (check if args.check else refresh)(Path(__file__).resolve().parents[1])
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, f'policy source: {error}\n')
