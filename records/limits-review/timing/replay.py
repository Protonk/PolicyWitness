"""Replay the timing guide on the extracted app and emit the observations as JSON.

Pass the app, its standalone Markdown and an unused output directory in /private/tmp.
With --actor-result, also read a phases/actor-pool/run.json from the same build.
"""
import argparse
import errno
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'docs'))
import markdown_reader
sys.path.insert(0, str(ROOT / 'tests/lib'))
from abi_golden import GOLDEN, policy_source_maximum


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fields(obj, *names):
    return {key: obj[key] for key in names}


def exec_deadlines(pw, out, build):
    # One worker and one phase. Each long-lived child exhausts its allowance until
    # the worker has less than one child's allowance left. The final read is independent.
    request = json.loads((out / 'read.json').read_bytes())
    trailing, = request['probe_plan']
    manifest = subprocess.check_output(['git', 'cat-file', 'blob', f"{build['commit']}:docs/limits.json"], cwd=ROOT)
    limits = {row['id']: row['value'] for row in json.loads(manifest)['limits']}
    child, budget = limits['exec_child_wait'], limits['exec_attempt_budget']
    # Fill the last partial allowance, then attempt one more spawn. Use the
    # inspected build's values only to choose inputs; check each outcome below.
    sleepers = (budget + child - 1) // child + 1
    if child >= budget or sleepers + 1 > limits['probe_steps']:
        raise ValueError('This single-plan replay needs room for a child deadline, a plan deadline, '
                         f'a refused spawn and a read (child={child}, budget={budget}, slots={limits["probe_steps"]}).')
    sleep_seconds = str(child // 1000 + 1)
    sleeper = '/bin/sleep'
    request['probe_plan'] = [
        dict(step_id=f'sleep-{i}',
             sandbox_check=dict(operation='process-exec*', filter=dict(kind='path', value=sleeper)),
             attempt=dict(kind='exec', action='spawn', target=sleeper, args=[sleep_seconds]))
        for i in range(sleepers)] + [trailing]
    path = out / 'exec.json'
    path.write_text(json.dumps(request))
    run = subprocess.run([pw, 'run', path], capture_output=True, timeout=limits['client_rpc_wait'] / 1000 + 15)
    (out / 'exec-result.json').write_bytes(run.stdout)
    envelope = json.loads(run.stdout)
    assert run.returncode == 0 and envelope['result']['normalized_outcome'] == 'finished', envelope['result']
    steps = envelope['data']['runner_result']['steps']
    assert [step['step_id'] for step in steps] == [step['step_id'] for step in request['probe_plan']]
    kinds = []
    observations = []
    for step in steps[:-1]:
        attempt = step['attempt']
        observation = attempt.get('exec_observation')
        item = dict(step=step['step_id'], **fields(attempt, 'rc', 'errno', 'result_source'))
        if attempt.get('child_pid'):
            collection, reap = observation['collection'], observation['reap']
            kind = collection['deadline_kind']
            assert attempt['rc'] == -1 and kind in ('child', 'plan')
            assert reap['stop_reason'] == 'reaped' and reap['last_wait']['rc'] == attempt['child_pid']
            item.update(child_pid=attempt['child_pid'], deadline_kind=kind,
                        leader_exit_observed=collection['leader_exit_observed'], reap=reap)
            kinds.append(kind)
        else:
            assert attempt['outcome'] == 'exec_failed' and attempt['errno'] == errno.ETIMEDOUT
            item.update(outcome=attempt['outcome'], child_pid=attempt.get('child_pid'))
            kinds.append('before_spawn')
        observations.append(item)
    assert kinds.index('child') < kinds.index('plan') < kinds.index('before_spawn')
    last = steps[-1]['attempt']
    assert last['result_source'] == 'worker' and last['rc'] == 0
    assert last['fresh_read']['content_hex'] == (out / 'document').read_bytes().hex()
    return dict(envelope_sha256=sha(run.stdout), cli=fields(envelope['result'], 'normalized_outcome', 'exit_code'),
                steps=observations, trailing_read_hex=last['fresh_read']['content_hex'])


def profile_capacity(pw, out, build, specimen):
    # Use exactly the same source for the host compiler and the ordinary admission path.
    golden = subprocess.check_output(['git', 'cat-file', 'blob', f"{build['commit']}:{GOLDEN}"], cwd=ROOT, text=True)
    maximum = policy_source_maximum(golden)
    version, rule = '(version 1)', '(allow default)'
    text = version.ljust(maximum + 1 - len(rule)) + rule
    specimen['policy']['sbpl_source'] = text
    profile = out / 'large.json'
    profile.write_text(json.dumps(specimen))
    native = subprocess.run([pw.with_name('sbpl-check'), '--request', profile], capture_output=True, check=True)
    run = subprocess.run([pw, 'run', profile], capture_output=True, timeout=40)
    (out / 'compiler.json').write_bytes(native.stdout)
    (out / 'admission.json').write_bytes(run.stdout)
    compile_record = json.loads(native.stdout)['data']['compile']
    refusal = json.loads(run.stdout)
    admission = refusal['data']['runner_result']['admission_failure']
    assert compile_record['ok'] and refusal['result']['normalized_outcome'] == 'bad_request'
    measured = len(text.encode())
    assert run.returncode == 1 and measured == maximum + 1
    assert fields(admission, 'field', 'actual', 'maximum', 'unit') == dict(
        field='policy.sbpl_source', actual=measured, maximum=maximum, unit='utf8_bytes')
    reply = refusal['data']['runner_result']
    assert reply.get('runner_subprocess') is None and reply['steps'] == []
    return dict(policy_sha256=sha(text.encode()), input_bytes=measured, compile=compile_record,
        cli=fields(refusal['result'], 'normalized_outcome', 'exit_code'), admission=admission)


def replay(app, guide, out, actor_result, policy_only):
    out.mkdir()
    pw = app / 'Contents/MacOS/policy-witness'
    subprocess.run(['/usr/bin/codesign', '--verify', '--deep', '--strict', app], check=True)
    build = json.loads(subprocess.check_output([pw, '--version']))['build']
    receipt = (app / 'Contents/Resources/Evidence/publication.json').read_bytes()
    assert receipt == (guide.parent / 'publication.json').read_bytes()
    publication = json.loads(receipt)
    digest = sha(guide.read_bytes())
    assert publication['build_contract'] == build['contract'] and publication['guide']['sha256'] == digest
    if policy_only:
        specimen = json.loads(subprocess.check_output([pw, 'example']))
        observed = profile_capacity(pw, out, build, specimen)
        (out / 'observations.json').write_text(json.dumps(dict(build=build, guide_sha256=digest,
            profile_capacity=observed), indent=2) + '\n')
        return
    doc = markdown_reader.read(guide)
    base = subprocess.check_output([pw, 'help']).decode().splitlines()
    assert 'result' in base
    card = subprocess.check_output([pw, 'help', 'result'])
    miss = subprocess.run([pw, 'help', 'result', 'junk'], capture_output=True)
    assert (miss.returncode, miss.stdout, miss.stderr) == (2, b'', b'Usage: help result\n')
    label, link = [s.strip() for s in card.decode().splitlines()[-2:]]
    filename, heading = label.split(' — ')
    assert filename == guide.name and doc.section(heading)
    relative = publication['guide']['path'] + '#which-wait-ended'
    expect = ('https://github.com/Protonk/PolicyWitness/blob/' + build['contract'][8:] + '/'
              if build['contract'].startswith('release:') else 'Local: ')
    assert link == expect + relative
    env = dict(os.environ, PW=str(pw), PW_WORK=str(out))

    def blocks(title):
        sec = doc.section(title)
        return [f.content for f in doc.fences('sh') if sec.holds(f.lines)]

    def shell(source, label, success=True):
        done = subprocess.run(['/bin/zsh', '-fc', source], capture_output=True, env=env, timeout=45)
        (out / (label + '.stdout')).write_bytes(done.stdout)
        (out / (label + '.stderr')).write_bytes(done.stderr)
        assert (done.returncode == 0) == success, (label, done.returncode, done.stderr)
        return done.stdout

    first, = [cmd for cmd in blocks('Run your first specimen') if 'fresh_read.content_hex' in cmd]
    duration, exhausted = blocks(heading)
    saved = out / 'result.json'
    content = shell(first, 'first').strip().decode()
    assert content == (out / 'document').read_bytes().hex()
    finished_bytes = saved.read_bytes()
    (out / 'finished.json').write_bytes(finished_bytes)
    finished = json.loads(finished_bytes)
    assert finished['result']['normalized_outcome'] == 'finished'
    client = finished['data']['runner_client']
    ms = int(shell(duration, 'finished-duration'))
    assert ms == client['ended_at_unix_ms'] - client['started_at_unix_ms']
    session = client['transport']
    assert session['clock_available']
    assert shell(exhausted, 'finished-phases') == b''
    observations = dict(build=build, guide_sha256=digest, card=[label, link],
        finished=dict(**fields(client, 'started_at_unix_ms', 'ended_at_unix_ms'), elapsed_ms=ms,
                      **fields(session, 'started_continuous_ns', 'ended_continuous_ns', 'timeout_ms'),
                      read_hex=content, exhausted_phases=[], envelope_sha256=sha(finished_bytes)))
    missing = {}
    for label, stamps, expected in [
            ('missing-start', {'ended_at_unix_ms': 5}, ''),
            ('missing-end', {'started_at_unix_ms': 3}, ''),
            ('reversed', {'started_at_unix_ms': 9, 'ended_at_unix_ms': 2}, '-7\n')]:
        saved.write_text(json.dumps({'data': {'runner_client': stamps}}))
        answer = shell(duration, label).decode()
        assert answer == expected
        missing[label] = dict(stamps=stamps, stdout=answer)
    observations['stamp_controls'] = missing
    saved.write_bytes(finished_bytes)

    floor = subprocess.run([pw, 'test-input', 'run', '--validator-total-timeout-ms', '1', out / 'read.json'],
                           capture_output=True, timeout=40)
    (out / 'no-validator.json').write_bytes(floor.stdout)
    saved.write_bytes(floor.stdout)
    envelope = json.loads(floor.stdout)
    assert floor.returncode == 1 and envelope['result']['normalized_outcome'] == 'validator_unavailable'
    phase, = envelope['data']['runner_result']['phases']
    assert phase['collection_status'] == 'budget_exhausted' and 'validator_subprocess' not in phase
    step = json.loads(shell(exhausted, 'floor-phases'))
    assert step['phase_id'] == phase['phase_id'] and step['attempt']['result_source'] == 'worker'
    assert step['attempt']['rc'] == 0 and step['attempt']['fresh_read']['content_hex'] == content
    observations['collection_floor'] = dict(cli=fields(envelope['result'], 'normalized_outcome', 'exit_code'),
        phase=fields(phase, 'phase_id', 'collection_status'), has_validator='validator_subprocess' in phase,
        read_hex=content, attempt=fields(step['attempt'], 'result_source', 'rc'), envelope_sha256=sha(floor.stdout))
    saved.write_bytes(finished_bytes)

    create, later = blocks('Deciding whether to repeat a run')
    shell(create, 'create', success=False)
    after_return = (out / 'late').exists()
    late = json.loads((out / 'late-result.json').read_bytes())
    assert not after_return
    assert (late['result']['normalized_outcome'], late['data']['runner_client']['submission']) == ('xpc_timeout', 'invoked')
    shell(later, 'later')
    contents = (out / 'late').read_bytes().hex()
    assert contents == '78'
    observations['delayed_create'] = dict(outcome=late['result']['normalized_outcome'],
        submission=late['data']['runner_client']['submission'], exists_after_return=after_return,
        later_hex=contents, envelope_sha256=sha((out / 'late-result.json').read_bytes()))

    observations['profile_capacity'] = profile_capacity(pw, out, build, json.loads((out / 'read.json').read_bytes()))

    if actor_result:
        actor_bytes = actor_result.read_bytes()
        actor = json.loads(actor_bytes)
        assert fields(actor['build'], 'commit', 'contract') == fields(build, 'commit', 'contract')
        saved.write_bytes(actor_bytes)
        output = shell(exhausted, 'actor-phases')
        bob = json.loads(output)
        assert (bob['step_id'], bob['phase_id'], bob['attempt']['rc'], bob['attempt']['result_source']) == ('Bob', 'Bob', 0, 'worker')
        a, b = actor['data']['runner_result']['phases']
        verdict, = a['validator_subprocess']['records']
        assert a['actor_id'] == verdict['step_id'] == 'Alice' and b['collection_status'] == 'budget_exhausted'
        assert 'validator_subprocess' not in b
        observations['actor_collection'] = dict(envelope_sha256=sha(actor_bytes),
            cli=fields(actor['result'], 'normalized_outcome', 'exit_code'), first_phase=a['phase_id'],
            first_verdict=fields(verdict, 'step_id', 'rc', 'operation'), second_phase=b['phase_id'],
            collection_status=b['collection_status'], second_has_validator='validator_subprocess' in b,
            attempt=fields(bob['attempt'], 'rc', 'result_source'), content_hex=bob['attempt']['fresh_read']['content_hex'])
        saved.write_bytes(finished_bytes)
    observations['exec_deadlines'] = exec_deadlines(pw, out, build)
    (out / 'observations.json').write_text(json.dumps(observations, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('app', 'guide', 'out', '--actor-result'):
        parser.add_argument(arg, type=Path)
    parser.add_argument('--policy-source-only', action='store_true', help='replay just the source capacity FAQ')
    args = parser.parse_args()
    replay(args.app.resolve(), args.guide.resolve(), args.out.resolve(), args.actor_result, args.policy_source_only)
