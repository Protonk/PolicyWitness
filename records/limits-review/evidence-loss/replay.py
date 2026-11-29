"""Replay the constructed equipment and transport text comparisons.

    tests/lib/python.sh records/limits-review/evidence-loss/replay.py REVISION WORK OUTPUT

REVISION is the commit whose runner and controller sources are exported with
git archive. WORK is an unused directory in /private/tmp. OUTPUT receives the
compact observations; the frames, envelopes and build products stay in WORK.
The Swift harness runs as the PWRunnerCoreTests executable of an exported copy
of runner/Sources. The Rust module is appended to the exported run_flow.rs and
run as one ignored test with its own target directory.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def run(command, log, **kwargs):
    with open(log, 'wb') as out:
        completed = subprocess.run(command, stdout=out, stderr=subprocess.STDOUT, **kwargs)
    if completed.returncode != 0:
        sys.exit(f'{command[0]} exited {completed.returncode}; see {log}')
    return completed


def tool(command):
    return subprocess.run(command, capture_output=True, text=True, check=True).stdout.strip().splitlines()[0]


def text_summary(value):
    if value is None:
        return None
    data = value.encode()
    return {'utf8_bytes': len(data), 'sha256': sha(data), 'last_24': value[-24:]}


def error_summary(error):
    if error is None:
        return None
    out = dict(error)
    if 'message' in out:
        out['message'] = text_summary(out['message'])
    return out


def find_transport_error(value, path=()):
    if isinstance(value, dict):
        if 'message_truncated' in value and 'domain_truncated' in value:
            return '.'.join(path), value
        for key, item in value.items():
            found = find_transport_error(item, path + (key,))
            if found:
                return found
    elif isinstance(value, list):
        for index, item in enumerate(value):
            found = find_transport_error(item, path + (str(index),))
            if found:
                return found
    return None


def summarize(envelope, exit_code):
    data = envelope['data']
    runner = data.get('runner_result')
    out = {'exit_code': exit_code,
           'result': {key: envelope['result'][key] for key in ('ok', 'normalized_outcome', 'exit_code')},
           'result_error': envelope['result']['error']}
    diagnostics = data.get('runner_sandbox_diagnostics')
    if diagnostics is not None:
        out['runner_sandbox_diagnostics'] = {
            'process_disposition': diagnostics['process_disposition'],
            'disposition_integrity': diagnostics['disposition_integrity'],
            'disposition_issues': [{k: issue[k] for k in ('kind', 'detail') if k in issue}
                                   for issue in diagnostics['disposition_issues']]}
    if runner is not None:
        out['runner_result'] = {
            'normalized_outcome': runner['normalized_outcome'], 'rc': runner['rc'],
            'error': text_summary(runner.get('error')),
            'preparation_failure': runner.get('preparation_failure'),
            'reporting_failure': runner.get('reporting_failure') and {
                **runner['reporting_failure'], 'diagnostic': runner['reporting_failure']['diagnostic']},
            'equipment_inventory': runner.get('equipment_inventory') and {
                key: runner['equipment_inventory'].get(key) for key in ('status', 'reason')}
                | {'error': error_summary(runner['equipment_inventory'].get('error'))},
            'equipment_bindings': [
                {key: row.get(key) for key in ('role', 'source', 'status', 'reason', 'signature_osstatus')}
                | {'error': error_summary(row.get('error'))} for row in runner.get('equipment_bindings') or []],
            'equipment_entitlements': [
                {key: row.get(key) for key in ('source', 'binding_ref', 'status')}
                | {'error': error_summary(row.get('error'))} for row in runner.get('equipment_entitlements') or []],
        }
    found = find_transport_error(data.get('runner_client'))
    if found:
        path, error = found
        out['transport_error'] = {'path': 'data.runner_client.' + path, **error,
                                  'message': text_summary(error['message'])}
    return out


def saved_error(envelope, where):
    runner = envelope['data']['runner_result']
    return runner['equipment_inventory']['error'] if where == 'inventory' else runner['equipment_bindings'][0]['error']


def main():
    revision, work, output = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    if work.exists():
        sys.exit(f'{work} already exists')
    commit = subprocess.check_output(['git', 'rev-parse', revision + '^{commit}'], cwd=ROOT, text=True).strip()
    tree, package, frames = work / 'tree', work / 'package', work / 'frames'
    tree.mkdir(parents=True)
    archive = subprocess.run(['git', 'archive', commit], cwd=ROOT, capture_output=True, check=True).stdout
    subprocess.run(['tar', '-x', '-C', str(tree)], input=archive, check=True)

    # Swift: the exported runner sources with the harness as the test executable.
    (package / 'Tests/PWRunnerCoreTests').mkdir(parents=True)
    subprocess.run(['cp', '-R', str(tree / 'runner/Sources'), str(package / 'Sources')], check=True)
    subprocess.run(['cp', str(tree / 'runner/Package.swift'), str(package)], check=True)
    swift_harness = (HERE / 'equipment-text.swift').read_bytes()
    (package / 'Tests/PWRunnerCoreTests/main.swift').write_bytes(swift_harness)
    swift_command = ['swift', 'run', '-Xswiftc', '-DPW_UNIT_TEST_CONTEXT', '--jobs', '4',
                     '--scratch-path', str(work / 'swift-build'), '--package-path', str(package),
                     'PWRunnerCoreTests', str(frames)]
    run(swift_command, work / 'swift.log')

    # Rust: one appended module in the exported run_flow.rs, isolated target directory.
    rust_module = (HERE / 'equipment_replay.rs').read_bytes()
    with open(tree / 'controller/src/run_flow.rs', 'ab') as source:
        source.write(rust_module)
    test_name = 'run_flow::evidence_loss_replay::equipment_text_frames_reach_saved_envelopes'
    cargo_command = ['cargo', 'test', '--jobs', '4', '--manifest-path', str(tree / 'controller/Cargo.toml'),
                     '--target-dir', str(work / 'cargo'), '--bin', 'policy-witness', '--',
                     '--include-ignored', '--exact', test_name]
    run(cargo_command, work / 'cargo.log', env={**os.environ, 'PW_EVIDENCE_LOSS_FRAMES': str(frames)})
    log = (work / 'cargo.log').read_text()
    if 'running 1 test' not in log or 'test result: ok. 1 passed' not in log:
        sys.exit('the replay test did not run exactly once and pass')

    swift = json.loads((frames / 'swift.json').read_bytes())
    exits = {row['id']: row['exit_code'] for row in json.loads((frames / 'rust.json').read_bytes())['cases']}
    cases, envelopes = [], {}
    for case in swift['cases']:
        envelope = json.loads((frames / f"{case['id']}.envelope.json").read_bytes())
        envelopes[case['id']] = envelope
        cases.append({**case, 'saved': summarize(envelope, exits[case['id']])})

    def same(a, b, where):
        return saved_error(envelopes[a], where) == saved_error(envelopes[b], where)

    def same_transport(a, b):
        return find_transport_error(envelopes[a]['data']['runner_client'])[1] == \
            find_transport_error(envelopes[b]['data']['runner_client'])[1]

    comparisons = {
        'message_only_constructor_exact_equals_longer': same('message-only-constructor-exact', 'message-only-constructor-longer', 'inventory'),
        'message_only_decoder_exact_equals_longer': same('message-only-decoder-exact', 'message-only-decoder-longer', 'inventory'),
        'native_exact_equals_longer': same('native-exact', 'native-longer', 'binding'),
        'domain_alpha_equals_beta_fixed_message': same('domain-alpha', 'domain-beta', 'binding'),
        'domain_alpha_equals_beta_synthesized_message': same('domain-alpha-synthesized', 'domain-beta-synthesized', 'binding'),
        'transport_exact_equals_longer': same_transport('transport-exact', 'transport-longer'),
        'transport_domain_alpha_equals_beta': same_transport('transport-domain-alpha', 'transport-domain-beta'),
    }
    observations = {
        'revision': commit,
        'tools': {'swift': tool(['swift', '--version']), 'cargo': tool(['cargo', '--version']),
                  'rustc': tool(['rustc', '--version']), 'macos': tool(['sw_vers', '-productVersion'])},
        'harness_sha256': {'equipment-text.swift': sha(swift_harness), 'equipment_replay.rs': sha(rust_module),
                           'replay.py': sha(Path(__file__).read_bytes())},
        'commands': {'swift': swift_command[:-1] + ['<frames>'], 'cargo': cargo_command,
                     'cargo_env': {'PW_EVIDENCE_LOSS_FRAMES': '<frames>'}},
        'swift_contract': swift['contract'],
        'decoder_overhead_utf8_bytes': swift['decoder_overhead_utf8_bytes'],
        'decoder_key_offset_utf8_bytes': swift['decoder_key_offset_utf8_bytes'],
        'comparisons': comparisons, 'cases': cases}
    # Local work paths are replaced so the committed extract names no checkout or user directory.
    rendered = json.dumps(observations, indent=1, sort_keys=True, ensure_ascii=False).replace(str(work), '<work>')
    output.write_text(rendered + '\n')
    print(json.dumps(comparisons, indent=1))


if __name__ == '__main__':
    main()
