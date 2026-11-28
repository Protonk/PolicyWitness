"""Project the worker's exec child deadline, attempt budget and reap grace.

The timing header owns the three allowances. Check reads its definitions as
text and compares the manifest rows, the margin in the attempt-budget account
and the margin in the Swift relationship check. Only refresh compiles the
worker's limits printer, and it writes nothing unless the compiled values
equal that reading.
"""
import argparse
import json
from pathlib import Path
import re
import subprocess
import tempfile

from policy_source import replace_value

HEADER = 'controller/tools/pw_probe_runner/pw_worker_timing.h'
MANIFEST = 'docs/limits.json'
SWIFT_TEST = 'runner/Tests/PWRunnerCoreTests/LimitsContractTests.swift'
PRINTER = 'tests/suites/runner_abi_layout/worker_limits.c'
CHECK_INPUTS = (HEADER, MANIFEST, SWIFT_TEST, 'docs/exec_timing.py', 'docs/policy_source.py')
LITERALS = ('PW_EXEC_CHILD_DEADLINE_MS_DEFAULT', 'PW_WORKER_WINDOW_MS',
            'PW_EXEC_ATTEMPT_BUDGET_MARGIN_MS', 'PW_EXEC_REAP_GRACE_MS')
BUDGET = 'PW_EXEC_ATTEMPT_BUDGET_MS_DEFAULT'
# pw_ticks_for_ms refuses a longer duration on every timebase.
LONGEST_MS = (2**64 - 1) // 1_000_000


def definition(header, name):
    # Read the whole line. A continued or commented definition must never be
    # mistaken for its first literal.
    bodies = re.findall(rf'^[ \t]*#[ \t]*define[ \t]+{name}\b([^\n]*)', header, re.M)
    if len(bodies) != 1:
        raise ValueError(f'{HEADER}: expected one definition of {name}')
    return bodies[0]


def allowances(header):
    values = {}
    for name in LITERALS:
        literal = re.fullmatch(r'[ \t]+(0|[1-9][0-9]*)L[ \t]*', definition(header, name))
        if not literal:
            raise ValueError(f'{name} requires one decimal long literal')
        values[name] = int(literal[1])
    if not re.fullmatch(r'[ \t]+\(PW_WORKER_WINDOW_MS - PW_EXEC_ATTEMPT_BUDGET_MARGIN_MS\)[ \t]*',
                        definition(header, BUDGET)):
        raise ValueError(f'{BUDGET} must be (PW_WORKER_WINDOW_MS - PW_EXEC_ATTEMPT_BUDGET_MARGIN_MS)')
    rows = {
        'exec_child_wait': values['PW_EXEC_CHILD_DEADLINE_MS_DEFAULT'],
        'exec_attempt_budget': values['PW_WORKER_WINDOW_MS'] - values['PW_EXEC_ATTEMPT_BUDGET_MARGIN_MS'],
        'exec_reap_grace': values['PW_EXEC_REAP_GRACE_MS'],
    }
    for row, value in rows.items():
        if not 1 <= value <= LONGEST_MS:
            raise ValueError(f'{row} must be a positive millisecond count the worker can convert to ticks, not {value}')
    return rows, values['PW_EXEC_ATTEMPT_BUDGET_MARGIN_MS']


def projections(root):
    rows, margin = allowances((root / HEADER).read_text())
    manifest_text = (root / MANIFEST).read_text()
    manifest = json.loads(manifest_text)
    changed = False
    for name, value in rows.items():
        row, = [row for row in manifest['limits'] if row['id'] == name]
        if type(row['value']) is not int or row['value'] != value:
            row['value'] = value
            changed = True
    budget, = [row for row in manifest['limits'] if row['id'] == 'exec_attempt_budget']
    account = replace_value(budget['behavior'],
                            r'The production default sits a nominal ([0-9,]+) ms below worker_sentinel_wait;',
                            f'{margin:,}')
    if account != budget['behavior']:
        budget['behavior'] = account
        changed = True
    return rows, {
        MANIFEST: json.dumps(manifest, indent=2, ensure_ascii=False) + '\n' if changed else manifest_text,
        SWIFT_TEST: replace_value((root / SWIFT_TEST).read_text(),
                                  r'^ +try expectEqual\(worker\.sentinelTimeoutMs - attemptBudget, ([0-9_]+),$',
                                  f'{margin:_}'),
    }


def compiled(root):
    """Macro values visible to the printer after it includes the worker source."""
    with tempfile.TemporaryDirectory(prefix='pw-exec-timing-') as tmp:
        exe = Path(tmp) / 'worker-limits'
        subprocess.run(['/usr/bin/xcrun', '--sdk', 'macosx', 'clang', '-std=c11', '-Wno-deprecated-declarations',
                        '-lsandbox', root / PRINTER, '-o', exe], check=True)
        lines = subprocess.check_output([exe], text=True, timeout=30).splitlines()
    printed = dict(line.split('=', 1) for line in lines)
    return {name: int(printed[name]) for name in ('exec_child_wait', 'exec_attempt_budget', 'exec_reap_grace')}


def project(root, *, write):
    rows, outputs = projections(root)
    stale = [name for name, value in outputs.items() if (root / name).read_text() != value]
    if not write:
        if stale:
            raise ValueError(f'stale exec allowances in {", ".join(stale)}; run make refresh')
        return
    native = compiled(root)
    if native != rows:
        raise ValueError(f'{PRINTER} printed {native} where {HEADER} declares {rows}; '
                         'check where each definition is visible before refreshing')
    for name in stale:
        (root / name).write_text(outputs[name])


def check(root):
    project(root, write=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    try:
        project(Path(__file__).resolve().parents[1], write=not args.check)
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as error:
        parser.exit(1, f'exec timing: {error}\n')
