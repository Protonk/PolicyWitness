"""Follow the timeout on each card through a real invocation of the signed client."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tests/lib'))
sys.path.insert(0, str(ROOT / 'tests/fixtures/caller_auth'))
from bundle import command, save
import porcelain


def guide_reference(pw, app, out, contract):
    topics = invoke(out, 'base-card', [pw, 'help']).decode().splitlines()
    assert 'result' in topics
    card = invoke(out, 'result-card', [pw, 'help', 'result'])
    path = out / 'result-tail'
    command(path, [pw, 'help', 'result', 'junk'], check=False)
    assert json.loads((path / 'command.json').read_text())['returncode'] == 2
    assert not (path / 'stdout').read_bytes() and (path / 'stderr').read_bytes() == b'Usage: help result\n'
    filename, heading = card.decode().splitlines()[-2].strip().split(' — ')
    destination = card.decode().splitlines()[-1].strip()
    path = 'docs/' + filename
    if contract.startswith('release:'):
        tag = contract.removeprefix('release:')
        prefix = f'https://github.com/Protonk/PolicyWitness/blob/{tag}/'
        document = subprocess.check_output(['git', 'cat-file', 'blob', f'{tag}:{path}'], cwd=ROOT)
    else:
        prefix = 'Local: '
        document = (ROOT / path).read_bytes()
    host_path = 'docs/RESPONSE.md'
    host_anchor = 'contract-reply-record-outcomes'
    assert (prefix + host_path + '#' + host_anchor).encode() in card
    response = (subprocess.check_output(['git', 'cat-file', 'blob', f'{tag}:{host_path}'], cwd=ROOT)
                if contract.startswith('release:') else (ROOT / host_path).read_bytes())
    assert response.count(f'<a id="{host_anchor}"></a>'.encode()) == 1
    assert destination == prefix + path + '#which-wait-ended'
    assert document.decode().splitlines().count('## ' + heading) == 1
    receipt = json.loads((app / 'Contents/Resources/Evidence/publication.json').read_bytes())
    assert receipt['build_contract'] == contract and receipt['guide']['path'] == path
    assert hashlib.sha256(document).hexdigest() == receipt['guide']['sha256']


def check(app, out):
    out.mkdir(parents=True)
    pw = app / 'Contents/MacOS/policy-witness'
    contract = json.loads(invoke(out, 'version', [pw, '--version']))['build']['contract']
    guide_reference(pw, app, out, contract)
    request = out / 'request.json'
    request.write_bytes(invoke(out, 'example', [pw, 'example']))
    # A named but uninstalled service exercises verify's real Mach client and
    # returns its capture. No launchd job or user registry is needed.
    service = 'com.policywitness.test.timeout.' + str(uuid.uuid4())
    registry = out / 'registry.json'
    save(registry, dict(schema_version=1, runners=[dict(
        id='timing', service_name=service, bundle_id=service, kind='byoxpc', scope='user',
        bundle_path=str(out / 'absent.xpc'), executable_path=str(out / 'absent'),
        contract=contract, signature=dict(valid=False, adhoc=False),
        entitlements=dict(keys=[]), installed_at_unix_ms=1)]))
    env = dict(os.environ, PW_RUNNER_REGISTRY=str(registry))
    observed = {}
    builtin_service = None
    for topic in ('run', 'runner'):
        card = invoke(out, topic + '-card', [pw, 'help', topic]).decode()
        section = card if topic == 'run' else card.split('\n  verify\n', 1)[1].split('\n  install\n', 1)[0]
        default, = re.findall(r'--timeout-ms <n>\n +default (\d+) ms$', section, re.MULTILINE)
        args = ['run', request] if topic == 'run' else ['runner', 'verify', '--id', 'timing']
        for name, tail, expected in [('omitted', [], int(default)), ('explicit', ['--timeout-ms', '1700'], 1700),
                                     ('zero', ['--timeout-ms', '0'], 1)]:
            label = topic + '-' + name
            result = json.loads(invoke(out, label, [pw, *args, *tail], env=env, allow_failure=True))
            if topic == 'run' and name == 'zero':
                assert result['result']['error'] == 'invalid value for --timeout-ms'
                assert result['data']['runner_client'] is None
                continue
            if topic == 'run' and name == 'omitted':
                assert result['result']['normalized_outcome'] == 'finished', (label, result['result'])
            client = result['data']['runner_client']
            argv = client['argv']
            if topic == 'run' and name == 'omitted':
                builtin_service = argv[-1]
            assert argv[argv.index('--timeout-ms') + 1] == str(expected), (label, argv)
            assert client['transport']['timeout_ms'] == expected, (label, client)
            observed[label] = expected
    # Enter the Swift client directly, with neither a timeout nor a controller deadline.
    raw = invoke(out, 'direct-client', [pw.with_name('pw-runner-client'), 'run', builtin_service, request])
    direct = porcelain.decode_bound(raw, 'capture', contract)
    assert direct['terminal'] == 'runner_reply' and direct['submission']['state'] == 'invoked'
    assert direct['timeout_ms'] == observed['run-omitted']
    save(out / 'observed.json', dict(**observed, direct_client=direct['timeout_ms']))


def invoke(out, name, argv, *, env=None, allow_failure=False):
    path = out / name
    command(path, argv, env=env, check=not allow_failure)
    return (path / 'stdout').read_bytes()


if __name__ == '__main__':
    check(*map(Path, sys.argv[1:]))
