"""Submit fixed exec workloads to a signed app through `run` and print what came back.

    tests/lib/python.sh records/build-refresh/exec-timing/signed_edges.py APP OUT WORKLOAD...

Each workload is one request with omitted timing overrides, built from the
app's own example. Its envelope is saved under OUT and one JSON line of
observations is printed. Nothing here asserts which side of an allowance the
app is on; the same inputs go to every build.

  child   One /bin/sleep 9.5, then a read.
  margin  Eleven /bin/sleep 20, one /bin/sleep 4, one /bin/sleep 20, then a read.
  replay  The timing replay's thirteen /bin/sleep 20, then a read.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

SLEEP = '/bin/sleep'
WORKLOADS = {
    'child': ['9.5'],
    'margin': ['20'] * 11 + ['4', '20'],
    'replay': ['20'] * 13,
}


def request(pw, seconds):
    specimen = json.loads(subprocess.check_output([pw, 'example']))
    specimen['policy']['sbpl_source'] = '(version 1) (allow default)'
    trailing = specimen['phases'][0]['actions'][0]
    steps = [dict(step_id=f'sleep-{index}-{value}',
                  sandbox_check=dict(operation='process-exec*', filter=dict(kind='path', value=SLEEP)),
                  attempt=dict(kind='exec', action='spawn', target=SLEEP, args=[value]))
             for index, value in enumerate(seconds)]
    specimen['phases'] = [dict(phase_id='exec-then-read', actions=steps + [trailing])]
    return specimen


def observe(pw, out, name):
    path = out / f'{name}-request.json'
    path.write_text(json.dumps(request(pw, WORKLOADS[name]), indent=2) + '\n')
    started = time.monotonic()
    run = subprocess.run([pw, 'run', path], capture_output=True, timeout=255)
    elapsed = round(time.monotonic() - started, 3)
    (out / f'{name}-envelope.json').write_bytes(run.stdout)
    (out / f'{name}-stderr.txt').write_bytes(run.stderr)
    envelope = json.loads(run.stdout)
    reply = envelope['data']['runner_result']
    steps = []
    for step in reply['steps']:
        attempt = step['attempt']
        item = dict(step=step['step_id'], rc=attempt.get('rc'), errno=attempt.get('errno'),
                    outcome=attempt.get('outcome'), child_pid=attempt.get('child_pid'),
                    exit_code=attempt.get('child_exit_code'), term_signal=attempt.get('child_term_signal'))
        observation = attempt.get('exec_observation')
        if observation:
            collection, reap = observation['collection'], observation['reap']
            item.update(deadline_kind=collection.get('deadline_kind'), collection_stop=collection.get('stop_reason'),
                        leader_exit_observed=collection.get('leader_exit_observed'),
                        reap_stop=reap.get('stop_reason'), reap_last_wait=reap.get('last_wait'))
        steps.append(item)
    print(json.dumps(dict(workload=name, sleeps=WORKLOADS[name], build=envelope['build'], returncode=run.returncode,
                          elapsed_seconds=elapsed, result=envelope['result'],
                          envelope_sha256=hashlib.sha256(run.stdout).hexdigest(), steps=steps)), flush=True)


if __name__ == '__main__':
    app, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    out.mkdir(parents=True)
    for workload in sys.argv[3:]:
        observe(app / 'Contents/MacOS/policy-witness', out, workload)
