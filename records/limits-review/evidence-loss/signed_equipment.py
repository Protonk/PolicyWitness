"""Read real equipment errors from a signed app through `policy-witness run`.

    tests/lib/python.sh records/limits-review/evidence-loss/signed_equipment.py APP WORK OUTPUT

APP is a signed PolicyWitness.app. WORK is an unused directory in /private/tmp
that receives the fixtures, requests and raw envelopes. OUTPUT receives the
compact observations. Each request names one actor whose selected worker is
replaced through `_test_overrides.actor_equipment_executable_paths`; the
packaged roles are still inspected first, and no actor launches.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys


def sha(data):
    return hashlib.sha256(data).hexdigest()


def text(value):
    if value is None:
        return None
    return {'text': value, 'utf8_bytes': len(value.encode())}


def main():
    app, work, output = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    if work.exists():
        sys.exit(f'{work} already exists')
    work.mkdir(parents=True)
    pw = app / 'Contents/MacOS/policy-witness'
    version = json.loads(subprocess.run([str(pw), '--version'], capture_output=True, check=True).stdout)
    contract = version['data']['contract']

    # Fixtures: an executable the host cannot read, a missing path, and an ad
    # hoc signature whose identifier is one byte over the 255-byte bound.
    source = work / 'tiny.c'
    source.write_text('int main(void) { return 0; }\n')
    unreadable = work / ('u' * 200)
    subprocess.run(['clang', '-o', str(unreadable), str(source)], check=True)
    os.chmod(unreadable, 0o111)
    long_identifier = work / 'long-identifier'
    subprocess.run(['clang', '-o', str(long_identifier), str(source)], check=True)
    identifier = 'i' * 256
    subprocess.run(['codesign', '-f', '-s', '-', '--identifier', identifier, str(long_identifier)],
                   check=True, capture_output=True)
    readback = subprocess.run(['codesign', '-d', '--verbose=2', str(long_identifier)],
                              capture_output=True, text=True).stderr
    fixtures = {'unreadable': unreadable, 'missing': work / 'absent-worker', 'long-identifier': long_identifier}

    cases = []
    for name, path in fixtures.items():
        request = {'contract': contract, 'specimen_id': f'equipment-{name}',
                   'actors': [{'actor_id': 'A', 'sandbox': {'mode': 'unapplied'}}],
                   'phases': [{'phase_id': 'p1', 'actor_id': 'A', 'actions': [{'step_id': 's1',
                       'extension': {'operation': 'issue', 'family': 'file', 'authority': 'read',
                                     'target': '/etc/hosts', 'token_ref': 't1'}}]}],
                   '_test_overrides': {'actor_equipment_executable_paths': {'selected': str(path)}}}
        request_path = work / f'{name}.json'
        request_path.write_text(json.dumps(request, indent=1) + '\n')
        command = [str(pw), 'run', str(request_path), '--timeout-ms', '60000']
        completed = subprocess.run(command, capture_output=True, timeout=90)
        (work / f'{name}.envelope.json').write_bytes(completed.stdout)
        (work / f'{name}.stderr.txt').write_bytes(completed.stderr)
        envelope = json.loads(completed.stdout)
        runner = envelope['data']['runner_result']
        rows = runner['equipment_bindings']
        override = next(i for i, row in enumerate(rows) if row['source'] == 'test_override')
        error = rows[override].get('error')
        cases.append({
            'id': name, 'override_path_utf8_bytes': len(str(path).encode()), 'exit_code': completed.returncode,
            'envelope_sha256': sha(completed.stdout),
            'result': {key: envelope['result'][key] for key in ('ok', 'normalized_outcome', 'exit_code')},
            'runner_normalized_outcome': runner['normalized_outcome'],
            'preparation_failure': runner['preparation_failure'],
            'packaged_bindings': [{key: row.get(key) for key in ('role', 'status')}
                                  for row in rows if row['source'] == 'packaged'],
            'override_binding_path': f'data.runner_result.equipment_bindings[{override}]',
            'override_binding': {key: rows[override].get(key) for key in ('role', 'status', 'reason', 'signature_osstatus')},
            'error': error and {**error, 'message': text(error.get('message'))},
            'entitlements': [{key: row.get(key) for key in ('source', 'binding_ref', 'status')}
                             | {'error': row.get('error') and {**row['error'], 'message': text(row['error'].get('message'))}}
                             for row in runner['equipment_entitlements'] if row['binding_ref'] == override],
            'disposition_integrity': envelope['data']['runner_sandbox_diagnostics']['disposition_integrity'],
            'disposition_issues': envelope['data']['runner_sandbox_diagnostics']['disposition_issues'],
        })
    observations = {'app': str(app), 'build': version['build'], 'contract': contract,
                    'macos': subprocess.check_output(['sw_vers', '-productVersion'], text=True).strip(),
                    'codesign_identifier_readback': [line for line in readback.splitlines() if line.startswith('Identifier=')],
                    'cases': cases}
    # Local work paths are replaced so the committed extract names no user directory.
    rendered = json.dumps(observations, indent=1, sort_keys=True, ensure_ascii=False).replace(str(work), '<work>')
    output.write_text(rendered + '\n')
    for case in cases:
        print(case['id'], case['override_binding'], json.dumps(case['error'], ensure_ascii=False))


if __name__ == '__main__':
    main()
