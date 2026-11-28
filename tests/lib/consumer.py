"""Read one JSON document: a controller envelope or a bare runner reply.

The document's versions are checked before anything else is interpreted. A
supported document is validated against the current contract: first its shape
against the goldens under tests/fixtures/contract/ (the readers' allowlists:
an unknown key at a recorded path is an error naming the path, a present key
must carry the golden's type, absence is allowed), then the record rules below.
A helper import inventory must carry `unfollowed_imports`.
Rejected policy-check payloads remain opaque inside their validated capture
wrappers; admitted helper envelopes are checked against the current shape.
An envelope whose own evidence admits its runner reply must report that
reply's outcome, with success and exit 0 exactly for `finished` and exit 1
otherwise; an absent, rejected or refused reply supplies no such mapping.
A `finished` reply carries no phase with a validator spawn failure, a decode
fault or a validator I/O error; which outcome such a phase selects is the
producer's classification and is not read here.
Evidence is then selected by field. No policy, specimen, errno rule, file or
production implementation is an input, and nothing here asserts agreement or
disagreement between the prediction and the attempt. Scenario expectations
belong to callers.

Public functions:

    validate(document)  -> [error, ...]   one version error, or the shape errors
    admitted_reply(document) -> reply     the reply the envelope's evidence admits, or None
    steps(document)     -> [step, ...]    the reply's steps after the version gate
    select(steps, ...)  -> [step, ...]    steps whose fields equal the given values
    lifecycle(document) -> view           the registered lifecycle account
"""
from copy import deepcopy
import json
from pathlib import Path
import unicodedata

import contract
from abi_golden import policy_source_maximum
import build_context
import lifecycle_contract
from lifecycle_adapter import read_lifecycle, summaries
from document_versions import is_envelope, version_errors, require_supported as _gate
from extension_evidence import validate_extensions, validate_fresh_read, validate_fresh_write
from phase_evidence import collection_problem, ownership_problem
from runner_client_capture import admitted_host_reply, validate_client


# The comparison record vocabulary (docs/PolicyWitness.md, "Reading a comparison record").
OBSERVATIONS = ('succeeded', 'permission_failure', 'other_failure', 'unavailable')
OBSERVATION_BASES = ('completed_worker_status', 'permission_errno', 'bootstrap_permission_result',
                     'spawned_child', 'no_completed_worker_result')
OPERATION_RELATIONS = ('matched', 'different', 'unresolved')
TARGET_RELATIONS = ('same_submitted', 'different_submitted', 'unresolved')
ORDERS = ('query_first', 'unestablished')
QUERY_PLAN_CODES = ('path_unresolved_at_planning', 'prediction_unavailable_pair', 'unrecognized_filter_kind')
LIFECYCLE_LIMITATIONS = ('attempt:lifecycle_unresolved', 'attempt:lifecycle_conflicting', 'attempt:unsupported',
                         'attempt:not_reached', 'attempt:started_without_result')
LIMITATIONS = frozenset(['query_plan:' + code for code in QUERY_PLAN_CODES] + list(LIFECYCLE_LIMITATIONS))
COMPARISON_KEYS = ('observation', 'observation_basis', 'operation_relation', 'target_relation', 'order', 'limitations')
# The worker's fixed source buffer less its terminating NUL (PW_SHM_POLICY_BYTES - 1):
# the bound on both members of the worker's EOF receipt, `worker_evidence.policy_read`.
POLICY_SOURCE_BYTES = policy_source_maximum()

# The shape goldens: per object path, every key the producers emit and its JSON
# type. `envelope_shape.json` is rooted at `envelope` and treats the runner
# reply as opaque; `response_shape.json` is rooted at `reply`. A key absent
# from the golden at its path belongs to no current document. A policy-check
# payload refused by helper admission is retained evidence, outside that shape.
_CONTRACT_DIR = Path(__file__).resolve().parents[1] / 'fixtures' / 'contract'
ENVELOPE_SHAPE = json.loads((_CONTRACT_DIR / 'envelope_shape.json').read_text())['shape']
REPLY_SHAPE = json.loads((_CONTRACT_DIR / 'response_shape.json').read_text())['shape']
# Paths whose contents another golden records, with that golden and its root.
_REROOTED = {'envelope.data.runner_result': (REPLY_SHAPE, 'reply')}
# Keys an object at a path always carries with a value. The goldens allow
# absence; a helper inventory that does not say whether the scan left an
# import form unfollowed would read as "none seen".
_REQUIRED = {
    'envelope.data.policy_check.envelope.data.import_inventory': ('unfollowed_imports',),
    'envelope.data.actor_policy_checks[].policy_check.envelope.data.import_inventory': ('unfollowed_imports',),
}
SPECIMEN_KEYS = ('request_path', 'request_sha256', 'policy', 'host', 'runner_provenance', 'app_provenance', 'binaries')
AUGMENTATION_STATUSES = ('not_requested', 'applied', 'failed', 'not_applicable')
IMPORT_STATUSES = ('complete', 'incomplete', 'failed', 'not_applicable')

# Attempt-to-query mapping: the operation and filter kind a completed attempt corresponds to.
ATTEMPT_OPERATIONS = {
    ('file', 'open_read'): ('file-read-data', 'path'), ('file', 'access'): ('file-read-data', 'path'),
    ('file', 'read_fresh'): ('file-read-data', 'path'),
    ('file', 'write_fresh'): ('file-write-data', 'path'),
    ('file', 'open_write'): ('file-write-data', 'path'), ('file', 'unlink'): ('file-write-unlink', 'path'),
    ('mach_lookup', 'bootstrap_look_up'): ('mach-lookup', 'global_name'),
    ('sysctl', 'read'): ('sysctl-read', 'sysctl_name'), ('exec', 'spawn'): ('process-exec*', 'path'),
    ('file', 'create'): (None, 'path'),
    ('file', 'create_fresh'): (None, 'path'),
}
PERMISSION_ERRNOS = (1, 13)
PERMISSION_OUTCOMES = ('open_failed', 'read_failed', 'write_failed', 'unlink_failed', 'access_failed', 'sysctl_failed', 'exec_failed')

PATH_FORMS = ('realpath_resolved', 'firmlink_resolved')
ATTEMPT_PATH_FORMS = ('realpath_resolved', 'parent_realpath_resolved')


# ---------------------------------------------------------------------------
# Version gate
# ---------------------------------------------------------------------------

def _reply(document):
    """The runner reply of a supported document, or None when the envelope has no reply."""
    if is_envelope(document):
        data = document.get('data') or {}
        return data.get('runner_result')
    return document


# ---------------------------------------------------------------------------
# Path forms
# ---------------------------------------------------------------------------

def _path_diagnostics_shape(path):
    """Required member types, independent of retained path-form relationships."""
    if not isinstance(path, dict) or not isinstance(path.get('input'), str):
        return ['path diagnostics require a string input']
    if 'same_as_input' not in path:
        return ['path diagnostics require same_as_input']
    same = path.get('same_as_input')
    if not isinstance(same, list) or any(not isinstance(x, str) for x in same):
        return ['same_as_input must be an array of strings']
    return []


def validate_path_diagnostics(path, *, forms=PATH_FORMS):
    """Validate the compact three-state representation without inferring resolution."""
    errors = _path_diagnostics_shape(path)
    if errors:
        return errors
    same = path['same_as_input']
    if len(set(same)) != len(same) or any(x not in forms for x in same):
        return ['same_as_input must contain unique supported form names']
    errors = []
    for name in forms:
        if (name in same) == (name in path):
            errors.append(f'{name} must be either listed in same_as_input or present, exclusively')
        if name in path and path[name] is not None:
            if not isinstance(path[name], str):
                errors.append(f'{name} must be a string or null')
            elif path[name] == path['input']:
                errors.append(f'{name} with identical UTF-8 bytes must be listed in same_as_input')
    return errors


def path_form(path, name, forms=PATH_FORMS):
    """'same_as_input', 'resolved', 'unavailable' or 'invalid' for one host path form."""
    if validate_path_diagnostics(path, forms=forms):
        return 'invalid'
    if name in path.get('same_as_input', []):
        return 'same_as_input'
    return 'unavailable' if path.get(name) is None else 'resolved'


# ---------------------------------------------------------------------------
# Step-level derivations from raw fields (classification tables, not verdicts)
# ---------------------------------------------------------------------------

def query_column(step):
    """The query channel's answer: allow or deny from a validator record, else unavailable."""
    query = step.get('sandbox_check') if isinstance(step, dict) else None
    if isinstance(query, dict) and query.get('result_source') == 'validator' and query.get('outcome') in ('allow', 'deny'):
        return query['outcome']
    return 'unavailable'


def expected_observation(attempt):
    """(observation, basis) the attempt channel's raw fields support."""
    if not isinstance(attempt, dict) or attempt.get('result_source') != 'worker':
        return ('unavailable', 'no_completed_worker_result')
    rc, outcome, errno = attempt.get('rc'), attempt.get('outcome'), attempt.get('errno')
    if attempt.get('requested_kind') == 'exec' and type(attempt.get('child_pid')) is int and attempt['child_pid'] > 0:
        return ('succeeded', 'spawned_child')
    if outcome == 'ok' and rc == 0:
        return ('succeeded', 'completed_worker_status')
    if type(rc) is int and rc != 0:
        if outcome in PERMISSION_OUTCOMES and errno in PERMISSION_ERRNOS:
            return ('permission_failure', 'permission_errno')
        if outcome == 'lookup_failed' and attempt.get('error') == 'bootstrap_look_up: kr=1100':
            return ('permission_failure', 'bootstrap_permission_result')
        return ('other_failure', 'completed_worker_status')
    return ('unavailable', 'no_completed_worker_result')


def same_submitted_string(left, right):
    """The record's target equality: canonically equivalent strings are equal.

    Two submitted strings with different UTF-8 bytes and one canonical form
    are `same_submitted`. Path-form `same_as_input` is a byte comparison and
    is checked separately in validate_path_diagnostics.
    """
    if isinstance(left, str) and isinstance(right, str):
        return unicodedata.normalize('NFC', left) == unicodedata.normalize('NFC', right)
    return left == right


def expected_relations(query, attempt):
    """(operation_relation, target_relation) from the submitted operations and targets."""
    mapping = ATTEMPT_OPERATIONS.get((attempt.get('requested_kind'), attempt.get('requested_action')))
    operation, filter_kind = mapping if mapping else (None, None)
    query_operation = query.get('operation') if isinstance(query.get('operation'), str) else ''
    broad = '*' in query_operation and not (operation == 'process-exec*' and query_operation == operation)
    if operation is None or broad:
        operation_relation = 'unresolved'
    else:
        operation_relation = 'matched' if operation == query_operation else 'different'
    if filter_kind is None or query.get('filter_kind') != filter_kind or \
            query.get('filter_value') is None or attempt.get('requested_path') is None:
        target_relation = 'unresolved'
    else:
        target_relation = ('same_submitted' if same_submitted_string(query['filter_value'], attempt['requested_path'])
                           else 'different_submitted')
    return operation_relation, target_relation


def _step_phase(runner, step):
    phases = runner.get('phases')
    if not isinstance(phases, list):
        return {}
    matches = [p for p in phases if isinstance(p, dict) and p.get('phase_id') == step.get('phase_id')
               and isinstance(p.get('action_ids'), list) and step.get('step_id') in p['action_ids']]
    return matches[0] if len(matches) == 1 else {}


def actor_form(runner):
    return isinstance(runner, dict) and runner.get('execution_form') == 'actors'


def actor_record(runner, actor_id):
    """The actor record named by `actor_id`, or {} when the reply has none."""
    actors = runner.get('actors')
    matches = [a for a in actors if isinstance(a, dict) and a.get('actor_id') == actor_id] if isinstance(actors, list) else []
    return matches[0] if len(matches) == 1 and isinstance(actor_id, str) else {}


ACTOR_SETUP_ESTABLISHED = ('applied', 'unapplied_declared')


def _setup_established(runner, owner):
    """The prerequisite for a release: the legacy run's application, or the
    owning actor's applied or declared setup."""
    if actor_form(runner):
        return actor_record(runner, owner.get('actor_id')).get('setup_status') in ACTOR_SETUP_ESTABLISHED
    return runner.get('sandboxed_after_apply') is True


def _worker_for(runner, owner):
    """The worker record that ran `owner` (a phase or step): the owning actor's
    subprocess in the actor form, the singular record otherwise."""
    if actor_form(runner):
        return actor_record(runner, owner.get('actor_id')).get('subprocess')
    return runner.get('runner_subprocess')


def _ordering_chain(runner, phase):
    ordering = phase.get('ordering')
    if not isinstance(ordering, dict):
        return False
    return all(ordering.get(k) is True for k in ('collection_closed_before_proceed', 'proceed_set', 'proceed_observed',
                                                   'worker_lifetime_established')) \
        and ordering.get('protocol_violations') == [] and _setup_established(runner, phase) \
        and phase.get('arrival_observed') is True


def eligible_order(runner, step):
    """True when the step's native record and the run's chain support query_first."""
    query = step.get('sandbox_check')
    if not isinstance(query, dict):
        return False
    phase = _step_phase(runner, step)
    if actor_form(runner) and (not isinstance(step.get('actor_id'), str) or step.get('actor_id') != phase.get('actor_id')):
        return False
    worker = _worker_for(runner, step) or {}
    validator = phase.get('validator_subprocess')
    if not isinstance(validator, dict):
        return False
    rc, err = query.get('native_rc'), query.get('errno')
    native = type(rc) is int and type(err) is int and query.get('rc') == rc and (
        (query.get('outcome') == 'allow' and rc == 0) or (query.get('outcome') == 'deny' and rc == 1 and err == 0))
    records = validator.get('records')
    if not isinstance(records, list):
        return False
    matches = [r for r in records if isinstance(r, dict) and r.get('step_id') == step.get('step_id')]
    associated = len(matches) == 1 and all(matches[0].get(k) == v for k, v in {
        'operation': query.get('operation'), 'filter_type': str(query.get('filter_kind')).upper(),
        'filter_value': None if query.get('filter_kind') == 'none' else query.get('filter_value'),
        'outcome': query.get('outcome'), 'rc': rc, 'errno': err}.items())
    return _ordering_chain(runner, phase) and query.get('result_source') == 'validator' and native and associated \
        and isinstance(worker, dict) and query.get('pid') == worker.get('pid')


# ---------------------------------------------------------------------------
# Shape: the goldens are allowlists
# ---------------------------------------------------------------------------

def _json_type(value):
    if value is None:
        return 'null'
    if isinstance(value, bool):
        return 'boolean'
    if isinstance(value, (int, float)):
        return 'number'
    if isinstance(value, str):
        return 'string'
    if isinstance(value, list):
        return 'array'
    return 'object'


def _validate_policy_check_reply(capture, path, shape, errors, expected_contract):
    """Admit only the current helper frame; keep rejected JSON opaque."""
    reply, status = capture['envelope'], capture.get('status')
    outcome = None
    if isinstance(reply, dict) and reply.get('kind') == 'sbpl_check' and \
            isinstance(reply.get('build'), dict) and \
            reply['build'].get('contract') == expected_contract:
        result = reply.get('result')
        candidate = result.get('normalized_outcome') if isinstance(result, dict) else None
        if isinstance(candidate, str) and candidate:
            outcome = candidate
    if outcome is None:
        if status != 'invalid_reply' and not (reply is None and status in
                ('unavailable', 'capture_error', 'parse_error', 'tool_error')):
            errors.append('data.policy_check.status requires an admitted helper envelope')
        return
    if status != outcome:
        errors.append('data.policy_check.status differs from the admitted helper outcome')
    validate_shape(reply, path, shape, errors, expected_contract)


def validate_shape(value, path, shape, errors, expected_contract=None):
    """Check one object and everything under it against the golden for its path.

    An unknown key is an error naming the path. A present, non-null key must
    carry the golden's type; a golden type of `null` constrains nothing. Absent
    keys are allowed: the goldens are allowlists, not required sets, except
    for the keys `_REQUIRED` names, which must be present and not null. Objects
    at a path another golden records (`_REROOTED`) continue under that golden.
    Policy-check admission precedes shape checks on its retained payload.
    """
    allowed = shape.get(path)
    if allowed is None or not isinstance(value, dict):
        return
    for key in _REQUIRED.get(path, ()):
        if value.get(key) is None:
            errors.append(f'{path}.{key} must be present and not null')
    for key, child in value.items():
        if key not in allowed:
            errors.append(f'unknown key {path}.{key}')
            continue
        child_path = f'{path}.{key}'
        if child_path == 'envelope.data.runner_client.transport':
            # Client admission independently governs this value; rejected or
            # unsupported captures remain opaque, even to shape traversal.
            continue
        if child_path == 'envelope.data.policy_check.envelope':
            _validate_policy_check_reply(value, child_path, shape, errors, expected_contract)
            continue
        actual = _json_type(child)
        if child is not None and allowed[key] != 'null' and actual != allowed[key]:
            errors.append(f'{child_path} is {actual}, not {allowed[key]}')
            continue
        rerooted = _REROOTED.get(child_path)
        if rerooted is not None:
            validate_shape(child, rerooted[1], rerooted[0], errors, expected_contract)
        elif isinstance(child, dict):
            validate_shape(child, child_path, shape, errors, expected_contract)
        elif isinstance(child, list):
            for item in child:
                validate_shape(item, child_path + '[]', shape, errors, expected_contract)


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def validate_exec_observation(attempt):
    """Validate optional worker observations without inventing facts from absence."""
    value = attempt.get('exec_observation')
    if value is None:
        return []
    def fail(reason):
        return ['exec observation: ' + reason]
    def integer(value, minimum=-(2**31), maximum=2**31-1):
        return type(value) is int and minimum <= value <= maximum
    def optional_positive(value):
        return value is None or integer(value, 1)
    pid = attempt.get('child_pid')
    if not (isinstance(value, dict) and integer(pid, 1)
            and attempt.get('requested_kind') == 'exec' and attempt.get('requested_action') == 'spawn'
            and attempt.get('result_source') == 'worker'
            and isinstance(attempt.get('lifecycle'), dict) and attempt['lifecycle'].get('summary') == 'completed'):
        return fail('requires a published worker exec with positive child PID')
    c, k, r = (value.get(name) for name in ('collection', 'cleanup', 'reap'))
    if not all(isinstance(v, dict) for v in (c, k, r)):
        return fail('required sections are not objects')
    out, err, wait = c.get('stdout'), c.get('stderr'), r.get('last_wait')
    if not all(isinstance(v, dict) for v in (out, err, wait)) or type(c.get('leader_exit_observed')) is not bool:
        return fail('missing collection streams, leader observation or last wait')
    for stream in (out, err):
        read, events = stream.get('read_errno'), stream.get('poll_revents')
        if not (type(stream.get('eof')) is bool and optional_positive(read) and read not in (4, 35)
                and (events is None or integer(events, -32768, 32767) and events & 0x28 and not events & 0x11)
                and not (stream['eof'] and (read is not None or events is not None))
                and not (read is not None and events is not None)):
            return fail('invalid stream observation')
    # Counts first, then the text they describe. A child can write the marker's
    # characters, so truncation is read from the counts; the marker is only
    # required to follow them.
    marker = '\n... [truncated]'
    for name, stream in (('stdout', out), ('stderr', err)):
        received, retained = stream.get('bytes_received'), stream.get('bytes_retained')
        truncated, exact = stream.get('truncated'), stream.get('text_exact')
        text = attempt.get(name)
        if not (integer(received, 0, 2**64-1) and integer(retained, 0, 1023)
                and type(truncated) is bool and type(exact) is bool):
            return fail(f'{name} stream counts: invalid count or indication')
        if retained > received or truncated != (received > retained):
            return fail(f'{name} stream counts: retained, received and truncated disagree')
        if (text is not None) != (retained > 0):
            return fail(f'{name} stream counts: text presence disagrees with retained bytes')
        if text is None:
            if not exact:
                return fail(f'{name} stream text: inexact reported without text')
            continue
        if not isinstance(text, str) or (truncated and not text.endswith(marker)):
            return fail(f'{name} stream text: truncated text does not end with the marker')
        if truncated and retained > 1023 - len(marker):
            return fail(f'{name} stream text: retained bytes leave no room for the marker')
        size = len((text[:-len(marker)] if truncated else text).encode('utf-8', 'surrogatepass'))
        if exact and size != retained:
            return fail(f'{name} stream text: exact length differs from retained bytes')
        if not exact and not (retained <= size <= 3 * retained and '\ufffd' in text):
            return fail(f'{name} stream text: not a replacement decoding of the retained bytes')
    wi, po = c.get('waitid_errno'), c.get('poll_errno')
    if not (optional_positive(wi) and optional_positive(po) and wi != 4 and po != 4):
        return fail('invalid terminal collection errno')
    for fault in (c.get('clock_fault'), r.get('clock_fault')):
        if fault is not None and not integer(fault, 1, 2**32-1):
            return fail('invalid local clock reason')
    stream_error = any(s.get(n) is not None for s in (out, err) for n in ('read_errno', 'poll_revents'))
    errors = wi is not None or po is not None or stream_error
    if wi is not None and c['leader_exit_observed']:
        return fail('waitid failure after already observed leader exit')
    if wi is not None and (po is not None or stream_error) or po is not None and stream_error:
        return fail('incompatible collection call branches')
    stop, fault, deadline = c.get('stop_reason'), c.get('clock_fault'), c.get('deadline_kind')
    if stop == 'leader_exit_and_eof':
        valid = c['leader_exit_observed'] and out['eof'] and err['eof'] and not errors and fault is None and deadline is None
    elif stop == 'deadline':
        valid = deadline in ('child', 'plan') and not errors and fault is None
    elif stop == 'observation_error':
        valid = errors and fault is None and deadline is None
    elif stop == 'clock_fault':
        valid = fault is not None and not errors and deadline is None
    else:
        valid = False
    if not valid:
        return fail('collection stop contradicts observations')
    def signal_valid(request, target):
        return (isinstance(request, dict) and integer(request.get('target')) and request['target'] == target
                and integer(request.get('signal')) and request['signal'] == 9
                and integer(request.get('rc')) and request['rc'] in (-1, 0)
                and (integer(request.get('errno'), 1) if request['rc'] == -1 else request.get('errno') is None))
    state, group, fallback = k.get('state'), k.get('group_request'), k.get('leader_fallback')
    if state == 'not_requested':
        valid = stop == 'leader_exit_and_eof' and group is None and fallback is None
    elif state == 'ownership_unconfirmed':
        valid = wi is not None and group is None and fallback is None
    elif state == 'requested':
        valid = stop != 'leader_exit_and_eof' and wi is None and signal_valid(group, -pid)
        if valid:
            expected = group['rc'] == -1 and group.get('errno') != 3
            valid = expected == (fallback is not None) and (fallback is None or signal_valid(fallback, pid))
    else:
        valid = False
    if not valid:
        return fail('cleanup request contradicts native call roles')
    rc, errno, status = wait.get('rc'), wait.get('errno'), wait.get('status')
    if not (integer(rc) and rc in (-1, 0, pid)
            and (integer(errno, 1) if rc == -1 else errno is None)
            and ((rc == pid and integer(status)) or (rc != pid and status is None))):
        return fail('invalid final wait observation')
    if status is not None:
        bits = status & 0x7f
        exit_code, signal = ((status >> 8) & 0xff if bits == 0 else -1), (bits if bits not in (0, 127) else 0)
    else:
        exit_code, signal = -1, 0
    if (not integer(attempt.get('child_exit_code')) or not integer(attempt.get('child_term_signal'))
            or attempt['child_exit_code'] != exit_code or attempt['child_term_signal'] != signal):
        return fail('legacy leader status does not match confirmed wait')
    failed_group = isinstance(group, dict) and group.get('rc') == -1 and group.get('errno') != 3
    stop = r.get('stop_reason')
    if stop == 'reaped':
        valid = rc == pid
    elif stop == 'wait_error':
        valid = rc == -1 and errno != 4
    elif stop in ('ownership_unconfirmed', 'group_request_failed', 'clock_fault', 'deadline'):
        valid = rc == 0 or (rc == -1 and errno == 4)
        if stop == 'ownership_unconfirmed':
            valid = valid and state == 'ownership_unconfirmed'
        elif stop == 'group_request_failed':
            valid = valid and state != 'ownership_unconfirmed' and failed_group
        else:
            valid = valid and state != 'ownership_unconfirmed' and not failed_group
            valid = valid and ((stop == 'clock_fault') == (r.get('clock_fault') is not None))
    else:
        valid = False
    return [] if valid else fail('reap stop contradicts final wait or branch priority')


def _step_record_shape(step):
    """The carried query/attempt records keep their required member types."""
    errors = []
    sid = step.get('step_id')
    query = step.get('sandbox_check')
    attempt = step.get('attempt')
    if not isinstance(query, dict):
        errors.append(f'{sid}: missing sandbox_check')
        query = {}
    if not isinstance(attempt, dict):
        errors.append(f'{sid}: missing attempt')
        attempt = {}
    if type(attempt.get('rc')) is not int:
        errors.append(f'{sid}: invalid attempt.rc')
    if attempt.get('errno') is not None and type(attempt.get('errno')) is not int:
        errors.append(f'{sid}: invalid attempt.errno')
    if not isinstance(query.get('operation'), str) or not isinstance(query.get('filter_kind'), str):
        errors.append(f'{sid}: missing sandbox_check.operation or filter_kind')
    return errors


def _validate_step(runner, step, failed_reporting):
    errors = _step_record_shape(step)
    sid = step.get('step_id')
    query = step.get('sandbox_check') if isinstance(step.get('sandbox_check'), dict) else {}
    attempt = step.get('attempt') if isinstance(step.get('attempt'), dict) else {}
    for key in ('requested_kind', 'requested_action'):
        if not isinstance(attempt.get(key), str):
            errors.append(f'{sid}: missing attempt.{key}')
    errors.extend(f'{sid}: {error}' for error in validate_fresh_read(attempt))
    errors.extend(f'{sid}: {error}' for error in validate_fresh_write(attempt))
    if not failed_reporting:
        errors.extend(f'{sid}: {error}' for error in validate_exec_observation(attempt))
    if query.get('outcome') == 'prediction_unavailable' and query.get('rc') != -1:
        errors.append(f'{sid}: unavailable prediction requires rc=-1')
    path = query.get('path_diagnostics')
    if path is not None:
        if not isinstance(path, dict) or (path.get('observer'), path.get('stage')) != ('runner_host', 'after_orchestration'):
            errors.append(f'{sid}: path diagnostics lack host/stage provenance')
        errors.extend(f'{sid}: {error}' for error in validate_path_diagnostics(path))
    attempt_path = attempt.get('path_diagnostics')
    if attempt_path is not None:
        if not isinstance(attempt_path, dict) or \
                (attempt_path.get('observer'), attempt_path.get('stage')) != ('runner_host', 'after_orchestration'):
            errors.append(f'{sid}: attempt path diagnostics lack host/stage provenance')
        if isinstance(attempt_path, dict):
            if attempt_path.get('input') != attempt.get('requested_path') or not isinstance(attempt.get('requested_path'), str):
                errors.append(f'{sid}: attempt path diagnostics input differs from requested_path')
            errors.extend(f'{sid}: attempt {error}' for error in validate_path_diagnostics(attempt_path, forms=ATTEMPT_PATH_FORMS))
    elif attempt.get('requested_kind') in ('file', 'exec') and isinstance(attempt.get('requested_path'), str) and attempt['requested_path']:
        errors.append(f'{sid}: file/exec attempt without path diagnostics')
    comparison = step.get('comparison')
    if failed_reporting:
        if comparison is not None:
            errors.append(f'{sid}: reporting failure must withhold every comparison')
        return errors
    if not isinstance(comparison, dict):
        errors.append(f'{sid}: missing comparison')
        return errors
    for key, allowed in (('observation', OBSERVATIONS), ('observation_basis', OBSERVATION_BASES),
                         ('operation_relation', OPERATION_RELATIONS), ('target_relation', TARGET_RELATIONS),
                         ('order', ORDERS)):
        if comparison.get(key) not in allowed:
            errors.append(f'{sid}: invalid comparison.{key}')
    limits = comparison.get('limitations')
    if not isinstance(limits, list) or any(not isinstance(x, str) for x in limits):
        errors.append(f'{sid}: invalid comparison.limitations')
        limits = []
    for limit in limits:
        if limit not in LIMITATIONS:
            errors.append(f'{sid}: limitation outside the vocabulary: {limit}')
    if len(set(limits)) != len(limits):
        errors.append(f'{sid}: repeated limitation')
    # Classification checks against the raw channel fields.
    observation, basis = expected_observation(attempt)
    if (comparison.get('observation'), comparison.get('observation_basis')) != (observation, basis):
        errors.append(f'{sid}: comparison.observation {comparison.get("observation")}/{comparison.get("observation_basis")} '
                      f'disagrees with the attempt fields ({observation}/{basis})')
    operation_relation, target_relation = expected_relations(query, attempt)
    if comparison.get('operation_relation') != operation_relation:
        errors.append(f'{sid}: comparison.operation_relation disagrees with the submitted operations ({operation_relation})')
    if comparison.get('target_relation') != target_relation:
        errors.append(f'{sid}: comparison.target_relation disagrees with the submitted targets ({target_relation})')
    eligible = eligible_order(runner, step)
    if comparison.get('order') == 'query_first' and not eligible:
        errors.append(f'{sid}: query_first lacks eligible record or ordering chain')
    if comparison.get('order') == 'unestablished' and eligible:
        errors.append(f'{sid}: eligible record with complete chain requires query_first')
    plan_limits = [l for l in limits if l.startswith('query_plan:')]
    if query.get('outcome') == 'prediction_unavailable':
        if query.get('result_source') != 'synthetic' or query.get('missing_reason') != 'query_not_requested':
            errors.append(f'{sid}: planning exclusion requires a synthetic query_not_requested record')
        if len(plan_limits) != 1:
            errors.append(f'{sid}: planning exclusion requires exactly one query_plan limitation')
    elif plan_limits:
        errors.append(f'{sid}: query_plan limitation without a planning exclusion')
    summary = (attempt.get('lifecycle') or {}).get('summary') if isinstance(attempt.get('lifecycle'), dict) else None
    expected_lifecycle = lifecycle_contract.LIMITATION_FOR_SUMMARY.get(summary) if summary else None
    lifecycle_limits = [l for l in limits if l.startswith('attempt:')]
    if lifecycle_limits != ([expected_lifecycle] if expected_lifecycle else []):
        errors.append(f'{sid}: lifecycle limitations {lifecycle_limits} disagree with attempt.lifecycle.summary {summary!r}')
    return errors


def _validate_capture(capture):
    errors = []
    if capture is not None:
        if not isinstance(capture, dict):
            errors.append('malformed compiled_profile')
        elif capture.get('status') == 'captured':
            if capture.get('producer') != 'worker' or capture.get('capture_stage') != 'before_apply':
                errors.append('compiled_profile requires worker/before_apply context')
        elif capture.get('status') == 'unavailable':
            if capture.get('producer') is not None or capture.get('capture_stage') is not None:
                errors.append('unavailable compiled_profile cannot claim capture context')
        else:
            errors.append('invalid compiled_profile status')
    return errors


def _validate_reply(runner):
    errors = _validate_capture(runner.get('compiled_profile'))
    if isinstance(runner.get('actors'), list):
        for actor in runner['actors']:
            if isinstance(actor, dict):
                errors.extend(f"{actor.get('actor_id')}: {error}" for error in
                              _validate_capture(actor.get('compiled_profile')))
    failure = runner.get('reporting_failure')
    failed_reporting = failure is not None
    if failed_reporting or runner.get('normalized_outcome') == 'runner_reporting_failed':
        if runner.get('normalized_outcome') != 'runner_reporting_failed' or runner.get('rc') != 1 or \
                not isinstance(runner.get('error'), str) or not runner['error']:
            errors.append('reporting failure requires a failed summary and diagnostic')
        if not isinstance(failure, dict) or failure.get('origin') != 'runner_host' or \
                not isinstance(failure.get('diagnostic'), str) or not failure['diagnostic'] or \
                type(failure.get('original_rc')) is not int or \
                not isinstance(failure.get('original_normalized_outcome'), str) or not failure['original_normalized_outcome'] or \
                (failure.get('original_error') is not None and not isinstance(failure['original_error'], str)) or \
                type(failure.get('evidence_retained')) is not bool:
            errors.append('invalid reporting_failure diagnostics')
        elif not failure['evidence_retained'] and (runner.get('steps') != [] or
                runner.get('runner_subprocess') is not None or runner.get('phases') != [] or
                runner.get('extensions') or runner.get('extension_events')):
            errors.append('reporting failure without evidence retention must omit steps, subprocesses and validator spawn evidence')
    steps_value = runner.get('steps')
    if not isinstance(steps_value, list):
        errors.append('steps is not a list')
        steps_value = []
    for step in steps_value:
        if not isinstance(step, dict):
            errors.append('step is not an object')
            continue
        if failed_reporting:
            errors.extend(_step_record_shape(step))
            for field in ('sandbox_check', 'attempt'):
                record = step.get(field)
                if isinstance(record, dict) and record.get('path_diagnostics') is not None:
                    errors.extend(f"{step.get('step_id')}: {field} {error}" for error in
                                  _path_diagnostics_shape(record['path_diagnostics']))
            if step.get('comparison') is not None:
                errors.append(f"{step.get('step_id')}: reporting failure must withhold every comparison")
        else:
            errors.extend(_validate_step(runner, step, failed_reporting))
    if failed_reporting:
        # Shape/producer/profile admission still applies. The retained ordinary
        # relationships belong to separately scoped evidence assessments.
        errors.extend(_worker_receipt_shape(runner.get('runner_subprocess')))
        if isinstance(runner.get('actors'), list):
            for actor in runner['actors']:
                if not isinstance(actor, dict):
                    errors.append('actor is not an object')
                else:
                    errors.extend(_worker_receipt_shape(actor.get('subprocess')))
        return errors
    if not failed_reporting:
        errors.extend(_validate_phases(runner))
        errors.extend(_finished_collection_errors(runner))
        errors.extend(validate_extensions(runner))
    if actor_form(runner):
        errors.extend(_validate_actors(runner, failed_reporting, steps_value))
        return errors
    errors.extend(_validate_worker(runner, runner.get('runner_subprocess'), failed_reporting, steps_value))
    return errors


ACTOR_SETUP_STATUSES = ('not_launched', 'launch_refused', 'transfer_failed', 'applied', 'unapplied_declared',
                        'setup_failed', 'exited_before_setup', 'setup_timeout', 'authority_setup_failed')


def _validate_actors(runner, failed_reporting, steps_value):
    """The actor form: per-actor records with their own subprocess accounts,
    no singular worker or policy projection, and actor identity on every
    phase and step."""
    errors = []
    for key in ('runner_subprocess', 'policy_sha256', 'sandboxed_after_apply', 'extensions'):
        if runner.get(key) is not None:
            errors.append('actor form carries singular ' + key)
    actors = runner.get('actors')
    if not isinstance(actors, list) or not actors or len(actors) > 8:
        return errors + ['actor form requires a bounded actors list']
    ids = []
    for index, actor in enumerate(actors):
        if not isinstance(actor, dict):
            errors.append('actor is not an object'); continue
        actor_id = actor.get('actor_id')
        if not isinstance(actor_id, str) or not actor_id or len(actor_id.encode('utf-8')) > 63 or '\0' in actor_id:
            errors.append('invalid actor_id')
        ids.append(actor_id)
        if actor.get('index') != index:
            errors.append('actor index disagrees with order')
        mode, setup = actor.get('mode'), actor.get('setup_status')
        if mode not in ('apply', 'unapplied') or setup not in ACTOR_SETUP_STATUSES:
            errors.append('invalid actor mode or setup status')
        if mode == 'unapplied' and (actor.get('applied') is not None or actor.get('policy_sha256') is not None
                                    or actor.get('policy_format') is not None or setup == 'applied'):
            errors.append('unapplied actor carries an application or policy claim')
        if mode == 'apply' and setup == 'unapplied_declared':
            errors.append('apply actor cannot declare an unapplied setup')
        count = actor.get('application_count')
        # Setup can time out before the worker's application publication arrives.
        # Final collection retains that application without making setup usable.
        if type(count) is not int or count not in (0, 1) or (count == 1) != (actor.get('applied') is True):
            errors.append('application_count disagrees with application publication')
        if setup == 'applied' and actor.get('applied') is not True:
            errors.append('applied setup lacks the worker\'s application publication')
        sub = actor.get('subprocess')
        launch = actor.get('launch')
        if sub is not None:
            if not isinstance(sub, dict) or not isinstance(launch, dict) or launch.get('pid') != sub.get('pid'):
                errors.append('actor subprocess lacks its matching launch record')
            errors.extend(_validate_worker(runner, sub, failed_reporting,
                                           [s for s in steps_value if s.get('actor_id') == actor_id]))
        elif launch is not None or setup in ('applied', 'unapplied_declared', 'setup_failed', 'authority_setup_failed', 'exited_before_setup', 'transfer_failed'):
            errors.append('actor setup claims a process that has no subprocess record')
        visits = actor.get('visits')
        if not isinstance(visits, list) or any(type(v) is not int or v < 1 for v in visits):
            errors.append('invalid actor visits')
        declared = [i + 1 for i, p in enumerate(runner.get('phases') or [])
                    if isinstance(p, dict) and p.get('actor_id') == actor_id]
        if visits != declared:
            errors.append('actor visits disagree with schedule')
    if len(set(ids)) != len(ids):
        errors.append('duplicate actor_id')
    phases = [p for p in runner.get('phases', []) if isinstance(p, dict)]
    seen = {}
    for phase in phases:
        owner = phase.get('actor_id')
        if owner not in ids:
            errors.append('phase names no actor')
            continue
        seen[owner] = seen.get(owner, 0) + 1
        if phase.get('actor_visit') != seen[owner]:
            errors.append('phase actor_visit disagrees with that actor\'s visit order')
        if phase.get('ordinal') not in (actor_record(runner, owner).get('visits') or []):
            errors.append('actor visits disagree with its phases')
    for step in steps_value:
        if step.get('actor_id') not in ids or _step_phase(runner, step).get('actor_id') != step.get('actor_id'):
            errors.append('step names no actor or another actor than its phase')
    return errors


def _worker_receipt_shape(sub):
    """Required receipt members survive degradation; values stay uninterpreted."""
    errors = []
    if sub is not None and not isinstance(sub, dict):
        return ['worker subprocess is not an object']
    if isinstance(sub, dict) and sub.get('policy_transfer_timeout') is not None:
        timeout = sub['policy_transfer_timeout']
        if not isinstance(timeout, dict) or any(type(timeout.get(k)) is not int
                for k in ('budget_ms', 'elapsed_ms', 'bytes_written', 'bytes_expected')):
            errors.append('invalid policy_transfer_timeout observation')
    evidence = sub.get('worker_evidence') if isinstance(sub, dict) else None
    read = evidence.get('policy_read') if isinstance(evidence, dict) else None
    if read is not None and (not isinstance(read, dict) or
            set(read) != {'bytes_expected', 'bytes_received'} or any(type(read[k]) is not int for k in read)):
        errors.append('invalid worker_evidence.policy_read receipt')
    return errors


def _validate_worker(runner, sub, failed_reporting, steps_value):
    """One worker record's transfer, readiness and policy-read observations."""
    errors = _worker_receipt_shape(sub)
    if not failed_reporting and isinstance(sub, dict) and sub.get('policy_transfer_timeout') is not None:
        timeout = sub['policy_transfer_timeout']
        if isinstance(timeout, dict) and all(type(timeout.get(k)) is int
                for k in ('budget_ms', 'elapsed_ms', 'bytes_written', 'bytes_expected')) and (
                any(timeout[k] < 0 for k in ('budget_ms', 'elapsed_ms', 'bytes_written', 'bytes_expected')) or
                timeout['budget_ms'] <= 0 or timeout['elapsed_ms'] < timeout['budget_ms'] or
                timeout['bytes_written'] > timeout['bytes_expected']):
            errors.append('invalid policy_transfer_timeout observation')
        if sub.get('policy_transfer_error') is not None or sub.get('poll_stop_reason') != 'policy_transfer_deadline':
            errors.append('policy_transfer_timeout conflicts with transfer stop/error')
    evidence = sub.get('worker_evidence') if isinstance(sub, dict) else None
    read = evidence.get('policy_read') if isinstance(evidence, dict) else None
    if read is not None:
        # The worker's EOF receipt. Both counts are required integers within the
        # source capacity; the host's own expectation on any transfer record agrees
        # with it; and a length refusal (operation 2, code 13) names the received
        # count while the counts differ. Unequal counts allow a pre-compile partial
        # observation, never later worker execution. A reporting-failure reply
        # retains contradictory values without comparisons; structure still applies.
        if not isinstance(read, dict) or set(read) != {'bytes_expected', 'bytes_received'} or \
                any(type(read[k]) is not int for k in read):
            pass  # The retained-receipt shape check already reports this.
        elif not failed_reporting:
            if any(not 0 <= read[k] <= POLICY_SOURCE_BYTES for k in read):
                errors.append('invalid worker_evidence.policy_read receipt')
            for key in ('policy_transfer_timeout', 'policy_transfer_error'):
                record = sub.get(key)
                if isinstance(record, dict) and record.get('bytes_expected') != read['bytes_expected']:
                    errors.append(f'{key} expectation disagrees with worker_evidence.policy_read')
            failure = evidence.get('failure')
            if isinstance(failure, dict) and failure.get('operation') == 2 and failure.get('code') == 13 and \
                    (failure.get('detail') != read['bytes_received'] or read['bytes_received'] == read['bytes_expected']):
                errors.append('length refusal detail disagrees with worker_evidence.policy_read')
            if read['bytes_received'] != read['bytes_expected']:
                after_read = (3, 4, 5, 6, 7, 8, 9, 10, 11)
                progress = evidence.get('progress')
                phases = runner.get('phases')
                if runner.get('sandboxed_after_apply') is True or sub.get('ready_byte_received') is True or \
                        sub.get('done_observed') is True or evidence.get('readiness') is not None or \
                        (isinstance(progress, dict) and progress.get('operation') in after_read) or \
                        (isinstance(failure, dict) and failure.get('operation') in after_read) or \
                        (isinstance(phases, list) and any(isinstance(p, dict) and
                         (p.get('arrival_observed') is True or p.get('completion_observed') is True or
                          (isinstance(p.get('ordering'), dict) and p['ordering'].get('proceed_observed') is True)) for p in phases)) or \
                        any(isinstance(s, dict) and isinstance(s.get('attempt'), dict) and
                            s['attempt'].get('result_source') == 'worker' for s in steps_value):
                    errors.append('unequal worker_evidence.policy_read counts contradict observations after the policy length check')
    if isinstance(sub, dict) and not failed_reporting and sub.get(lifecycle_contract.RECORD_KEY) is None:
        errors.append('worker subprocess without runner_subprocess.disposition')
    return errors


def _validate_phases(runner):
    phases = runner.get('phases')
    actors = actor_form(runner)
    if not isinstance(phases, list) or len(phases) > (16 if actors else 8):
        return ['phases must be a bounded array']
    errors, ids, actions = [], [], []
    launched = any(isinstance(a, dict) and a.get('subprocess') is not None for a in runner.get('actors') or []) if actors \
        else runner.get('runner_subprocess') is not None
    if launched and not phases:
        errors.append('a worker subprocess requires phase evidence')
    for index, phase in enumerate(phases):
        if not isinstance(phase, dict):
            errors.append('phase is not an object'); continue
        pid = phase.get('phase_id')
        if not isinstance(pid, str) or not pid or len(pid.encode('utf-8')) > 63 or '\0' in pid:
            errors.append('invalid phase_id')
        ids.append(pid)
        if type(phase.get('ordinal')) is not int or phase['ordinal'] != index + 1:
            errors.append('phase ordinal disagrees with sequence')
        action_ids = phase.get('action_ids')
        if not isinstance(action_ids, list) or any(not isinstance(x, str) or
                len(x.encode('utf-8')) > 63 or '\0' in x or actors and not x for x in action_ids):
            errors.append('invalid phase action_ids')
        else:
            actions.extend(action_ids)
        if phase.get('collection_status') not in ('not_reached', 'not_needed', 'collected', 'budget_exhausted', 'clock_unavailable'):
            errors.append('invalid phase collection_status')
        problem = collection_problem(phase)
        if problem:
            errors.append(problem)
        problem = ownership_problem(runner, phase)
        if problem:
            errors.append(problem)
        # The host receiver assigns three kinds to a rejected validator frame.
        validator = phase.get('validator_subprocess')
        fault = validator.get('decode_fault') if isinstance(validator, dict) else None
        if isinstance(fault, dict) and fault.get('kind') not in ('utf8', 'json', 'structure'):
            errors.append(f'phase {json.dumps(pid)} decode_fault.kind is not utf8, json or structure')
        for key in ('arrival_observed', 'completion_observed'):
            if type(phase.get(key)) is not bool:
                errors.append('invalid phase ' + key)
        ordering = phase.get('ordering')
        if not isinstance(ordering, dict):
            ordering = {}
        if phase.get('completion_observed') is True and (phase.get('arrival_observed') is not True or ordering.get('proceed_observed') is not True):
            errors.append('phase completion lacks arrival or acknowledgement')
        # A later phase of another actor may arrive after an unfinished phase;
        # the missing completion edge stays visible on the earlier phase. The
        # same actor's next visit still requires its previous completion.
        previous = phases[index - 1] if index and isinstance(phases[index - 1], dict) else {}
        same_owner = not actors or previous.get('actor_id') == phase.get('actor_id')
        if phase.get('arrival_observed') is True and index and same_owner and previous.get('completion_observed') is not True:
            errors.append('phase arrival lacks preceding completion')
        if ordering.get('collection_closed_before_proceed') is True and phase.get('arrival_observed') is not True:
            errors.append('collection closure lacks phase arrival')
        errors.extend(_validate_ordering(runner, phase))
    if len({str(x) for x in ids}) != len(ids) or len(set(actions)) != len(actions):
        errors.append('duplicate phase/action identity')
    steps = [x for x in runner.get('steps', []) if isinstance(x, dict)]
    events = runner.get('extension_events', [])
    events = [x for x in events if isinstance(x, dict)] if isinstance(events, list) else []
    step_ids = [x.get('step_id') for x in steps]
    event_ids = [x.get('step_id') for x in events]
    all_ids = step_ids + event_ids
    from actor_evidence import preparation_failure_valid
    if preparation_failure_valid(runner):
        return errors
    if len(actions) > 256 or any(not isinstance(x, str) for x in all_ids) or \
            sorted(actions) != sorted(x for x in all_ids if isinstance(x, str)) or \
            [x for x in actions if x in step_ids] != step_ids or [x for x in actions if x in event_ids] != event_ids or \
            any(not _step_phase(runner, action) for action in steps + events):
        errors.append('phase actions do not partition the ordered steps')
    return errors


def _finished_collection_errors(runner):
    """A necessary condition of `finished`: no phase's collection failed to
    spawn, to decode or in validator I/O. One error per phase and fault."""
    if runner.get('normalized_outcome') != 'finished':
        return []
    errors = []
    phases = runner.get('phases')
    for phase in phases if isinstance(phases, list) else []:
        if not isinstance(phase, dict):
            continue
        validator = phase.get('validator_subprocess')
        validator = validator if isinstance(validator, dict) else {}
        for name, value in (('validator_spawn_failure', phase.get('validator_spawn_failure')),
                            ('validator_subprocess.decode_fault', validator.get('decode_fault')),
                            ('validator_subprocess.io_error', validator.get('io_error'))):
            if value is not None:
                errors.append(f'finished reply carries phase {json.dumps(phase.get("phase_id"))} {name}')
    return errors


def _validate_ordering(runner, phase):
    errors = []
    worker = _worker_for(runner, phase)
    validator = phase.get('validator_subprocess')
    if validator is not None and not isinstance(validator, dict):
        errors.append('invalid phase validator subprocess')
    validator = validator if isinstance(validator, dict) else {}
    spawn = phase.get('validator_spawn_failure')
    if spawn is not None:
        if not isinstance(spawn, dict) or spawn.get('origin') != 'runner_host' or spawn.get('operation') != 'posix_spawn' or \
                not isinstance(spawn.get('executable_path'), str) or not spawn['executable_path'] or \
                type(spawn.get('return_code')) is not int or spawn['return_code'] == 0 or \
                not isinstance(spawn.get('diagnostic'), str):
            errors.append('invalid validator_spawn_failure record')
        elif phase.get('validator_subprocess') is not None:
            errors.append('validator_spawn_failure cannot coexist with a validator subprocess')
    if not isinstance(worker, dict):
        return errors
    ordering = phase.get('ordering')
    if not isinstance(ordering, dict):
        return ['phase ordering is required beside a worker subprocess']
    for key in ('collection_closed_before_proceed', 'proceed_set', 'proceed_observed', 'worker_lifetime_established'):
        if type(ordering.get(key)) is not bool:
            errors.append('invalid ordering.' + key)
    disposition = ordering.get('validator_disposition')
    if disposition not in ('not_invoked', 'not_needed', 'not_spawned', 'reaped', 'unconfirmed'):
        errors.append('invalid ordering.validator_disposition')
    faults = ordering.get('protocol_violations')
    if not isinstance(faults, list) or any(not isinstance(x, str) for x in faults):
        errors.append('invalid ordering.protocol_violations')
        faults = []
    c, s, o = (ordering.get(k) is True for k in ('collection_closed_before_proceed', 'proceed_set', 'proceed_observed'))
    contradictions = []
    if s and not c:
        contradictions.append('release_without_collection_closure')
    if o and not s:
        contradictions.append('acknowledgement_without_release')
    if (s or o) and not _setup_established(runner, phase):
        contradictions.append('release_without_successful_application')
    failure = ((worker.get('worker_evidence') or {}).get('failure') or {})
    if failure.get('operation') == 11 and type(phase.get('ordinal')) is int and failure.get('index') == phase['ordinal'] - 1 and (o or any((x.get('attempt') or {}).get('result_source') == 'worker'
                                                     for x in runner.get('steps', []) if isinstance(x, dict) and x.get('phase_id') == phase.get('phase_id'))):
        contradictions.append('attempt_or_acknowledgement_after_proceed_failure')
    for fault in contradictions:
        if fault not in faults:
            errors.append('unmarked ordering protocol violation: ' + fault)
    if c != (disposition != 'not_invoked'):
        errors.append('ordering collection decision disagrees with validator disposition')
    if disposition == 'reaped' and validator.get('reaped') is not True:
        errors.append('ordering reaped disposition lacks validator reap evidence')
    if disposition == 'unconfirmed' and (not validator or validator.get('reaped') is not False):
        errors.append('ordering unconfirmed disposition lacks validator evidence')
    if disposition in ('not_needed', 'not_spawned', 'not_invoked') and validator:
        errors.append('ordering terminal decision contradicts validator subprocess')
    return errors


def _subject_path_problem(root, path):
    """Resolve a present location without interpreting its target or issue."""
    if not isinstance(path, list) or any(not isinstance(part, str) for part in path):
        return 'must be an array of strings'
    current = root
    for position, part in enumerate(path):
        if isinstance(current, dict):
            if part not in current:
                return f'component {position} names an absent object key'
            current = current[part]
        elif isinstance(current, list):
            if not (part.isascii() and part.isdecimal() and (part == '0' or not part.startswith('0'))):
                return f'component {position} is not a canonical array position'
            # Bound the decimal conversion by the actual collection size;
            # an arbitrarily long numeric component is simply out of range.
            if len(part) > len(str(len(current))) or int(part) >= len(current):
                return f'component {position} is outside the retained array'
            current = current[int(part)]
        else:
            return f'component {position} traverses a non-container'
    return None


def _validate_diagnostic_subjects(diagnostics, runner):
    errors = []
    scopes = [('data.runner_sandbox_diagnostics', diagnostics)]
    actors = diagnostics.get('actors')
    if isinstance(actors, list):
        scopes.extend((f'data.runner_sandbox_diagnostics.actors[{index}]', actor)
                      for index, actor in enumerate(actors) if isinstance(actor, dict))
    for location, scope in scopes:
        issues = scope.get('disposition_issues')
        if not isinstance(issues, list):
            continue  # The envelope's shape owner checks containers.
        for index, issue in enumerate(issues):
            if not isinstance(issue, dict) or 'subject_path' not in issue:
                continue
            problem = _subject_path_problem(runner, issue['subject_path'])
            if problem is not None:
                errors.append(f'{location}.disposition_issues[{index}].subject_path {problem}')
    return errors


def _validate_envelope(document, expected_contract, *, allow_fixture_json=False):
    errors = []
    data = document.get('data')
    if not isinstance(data, dict):
        return ['data is not an object']
    specimen = data.get('specimen')
    if not isinstance(specimen, dict):
        errors.append('missing data.specimen')
    else:
        for key in SPECIMEN_KEYS:
            if key not in specimen:
                errors.append(f'missing data.specimen.{key}')
        digest = specimen.get('request_sha256')
        if digest is not None and not (isinstance(digest, str) and len(digest) == 64 and
                                       all(c in '0123456789abcdef' for c in digest)):
            errors.append('data.specimen.request_sha256 is not a lowercase SHA-256 digest')
        if digest is not None and specimen.get('request_path') is None:
            errors.append('data.specimen.request_sha256 names bytes read from no request path')
        policy = specimen.get('policy')
        if not isinstance(policy, dict):
            errors.append('data.specimen.policy is not an object')
        else:
            augmentation = policy.get('augmentation')
            if not isinstance(augmentation, dict) or augmentation.get('status') not in AUGMENTATION_STATUSES or \
                    not isinstance(augmentation.get('applied'), list):
                errors.append('invalid data.specimen.policy.augmentation')
            imports = policy.get('imports')
            if not isinstance(imports, dict) or imports.get('status') not in IMPORT_STATUSES or \
                    not isinstance(imports.get('records'), list):
                errors.append('invalid data.specimen.policy.imports')
            elif imports['status'] in ('failed', 'not_applicable') and (imports.get('records') or imports.get('closure_sha256') is not None):
                errors.append('an unrun imports scan carries no records or closure hash')
        host = specimen.get('host')
        if not isinstance(host, dict) or any(k not in host for k in ('macos_version', 'macos_build', 'kernel_release', 'arch')):
            errors.append('invalid data.specimen.host')
        binaries = specimen.get('binaries')
        if not isinstance(binaries, dict) or any(k not in binaries for k in ('service', 'worker', 'validator', 'unentitled_worker')):
            errors.append('invalid data.specimen.binaries')
        else:
            for role, record in binaries.items():
                if record is None:
                    continue
                if not isinstance(record, dict) or record.get('verification') not in ('match', 'mismatch', 'unavailable') or \
                        (record['verification'] == 'match') != (record.get('reason') is None):
                    errors.append(f'invalid data.specimen.binaries.{role}')
        app = specimen.get('app_provenance')
        if app is not None and (not isinstance(app, dict) or set(app) != {'evidence_manifest_path', 'evidence_verify'}):
            errors.append('data.specimen.app_provenance carries keys other than the manifest path and verify report')
    errors.extend(validate_client(data.get('runner_client'), data.get('runner_result'), expected_contract, allow_fixture_json=allow_fixture_json))
    diagnostics = data.get('runner_sandbox_diagnostics')
    if diagnostics is not None and not isinstance(diagnostics, dict):
        errors.append('data.runner_sandbox_diagnostics is not an object')
    if isinstance(diagnostics, dict):
        errors.extend(_validate_diagnostic_subjects(diagnostics, data.get('runner_result')))
    if diagnostics is not None and data.get('runner_result') is None:
        errors.append('client observations cannot supply host-derived sandbox diagnostics')
    return errors


def admitted_reply(document, expected_contract, *, allow_fixture_json=False):
    """The runner reply this envelope's own evidence admits, or None.

    The envelope passes the version gate, its client capture independently
    admits complete host bytes, and their producer and compiled-profile
    context pass the gates this reader applies. Neither the result fields nor
    any other controller-authored field is consulted. A body retained after
    admission failed, an absent reply and a rejected capture supply nothing.

    This reader does not restate the controller's collection-capacity gate. A
    reply the controller refuses for capacity alone is outside what it reads:
    it would be admitted here and its envelope reported as inconsistent.
    """
    if not is_envelope(document) or version_errors(document, expected_contract):
        return None
    data = document.get('data')
    if not isinstance(data, dict):
        return None
    reply = admitted_host_reply(data.get('runner_client'), expected_contract, allow_fixture_json=allow_fixture_json)
    if not isinstance(reply, dict) or version_errors(reply, expected_contract):
        return None
    actors = reply.get('actors') if isinstance(reply.get('actors'), list) else []
    profiles = [reply.get('compiled_profile')] + [a.get('compiled_profile') for a in actors if isinstance(a, dict)]
    if any(_validate_capture(profile) for profile in profiles):
        return None
    return reply


def _admitted_outcome(document, expected_contract, allow_fixture_json):
    reply = admitted_reply(document, expected_contract, allow_fixture_json=allow_fixture_json)
    outcome = reply.get('normalized_outcome') if reply is not None else None
    return outcome if isinstance(outcome, str) else None


def _validate_result(document, expected_contract, *, allow_fixture_json=False):
    """An admitted reply's outcome determines the envelope's outcome, success flag and exit code."""
    outcome = _admitted_outcome(document, expected_contract, allow_fixture_json)
    if outcome is None:
        return []
    result = document.get('result')
    if not isinstance(result, dict):
        return [f'result is not an object beside the admitted reply outcome {outcome!r}']
    finished = outcome == 'finished'
    spelled = lambda key: json.dumps(result[key]) if key in result else 'absent'
    errors = []
    if type(result.get('normalized_outcome')) is not str or result['normalized_outcome'] != outcome:
        errors.append(f'result.normalized_outcome is {spelled("normalized_outcome")}, '
                      f'not the admitted reply outcome {json.dumps(outcome)}')
    if type(result.get('ok')) is not bool or result['ok'] is not finished:
        errors.append(f'result.ok is {spelled("ok")}, not {json.dumps(finished)} '
                      f'for the admitted reply outcome {json.dumps(outcome)}')
    expected_exit = 0 if finished else 1
    if type(result.get('exit_code')) is not int or result['exit_code'] != expected_exit:
        errors.append(f'result.exit_code is {spelled("exit_code")}, not {expected_exit} '
                      f'for the admitted reply outcome {json.dumps(outcome)}')
    return errors


def validate(document, expected_contract, *, allow_fixture_json=False):
    """The single version error, or every shape and record error of a supported document."""
    errors = version_errors(document, expected_contract)
    if errors:
        return errors
    if is_envelope(document):
        validate_shape(document, 'envelope', ENVELOPE_SHAPE, errors, expected_contract)
        errors.extend(_validate_envelope(document, expected_contract, allow_fixture_json=allow_fixture_json))
        errors.extend(_validate_result(document, expected_contract, allow_fixture_json=allow_fixture_json))
        runner = _reply(document)
        if runner is not None:
            errors.extend(_validate_reply(runner))
        return errors
    validate_shape(document, 'reply', REPLY_SHAPE, errors)
    errors.extend(_validate_reply(document))
    return errors


# ---------------------------------------------------------------------------
# Accessors
# ---------------------------------------------------------------------------

def steps(document, expected_contract):
    """The reply's steps, after the version gate; [] when the envelope has no reply."""
    _gate(document, expected_contract)
    runner = _reply(document)
    if runner is None:
        return []
    value = runner.get('steps')
    return deepcopy(value) if isinstance(value, list) else []


def _lookup(step, path):
    current = step
    for key in path.split('.'):
        if not isinstance(current, dict) or key not in current:
            return ('<absent>',)
        current = current[key]
    return current


def select(steps_value, **fields):
    """Steps whose fields equal the given values.

    Keys name comparison fields directly (`observation`, `operation_relation`,
    `order`, `limitations`, ...), `query` for the query channel's answer
    (allow, deny or unavailable), `step_id`, or any dotted path spelled with
    `__` (`attempt__errno=13`, `sandbox_check__outcome='deny'`). A value of
    `select.ABSENT` matches a missing key; `None` matches an explicit null.
    """
    chosen = []
    for step in steps_value:
        if not isinstance(step, dict):
            continue
        ok = True
        for key, wanted in fields.items():
            if key == 'query':
                got = query_column(step)
            elif key in COMPARISON_KEYS:
                got = _lookup(step, 'comparison.' + key)
            else:
                got = _lookup(step, key.replace('__', '.'))
            if got == ('<absent>',):
                got = ABSENT
            if got != wanted:
                ok = False
                break
        if ok:
            chosen.append(step)
    return chosen


class _Absent:
    def __repr__(self):
        return '<absent>'


ABSENT = _Absent()
select.ABSENT = ABSENT


def lifecycle(document, expected_contract):
    """The registered lifecycle account of a supported document."""
    _gate(document, expected_contract)
    envelope = document if is_envelope(document) else {
        'build': {'contract': expected_contract}, 'kind': 'run', 'data': {'runner_result': document}}
    view = read_lifecycle(envelope, expected_contract)
    return {'reporting': view['reporting'], 'summaries': summaries(view), 'record': view['record'],
            'malformed': view['malformed'],
            'projections': {k: view['projections'].get(k) for k in
                            ('process_disposition', 'termination_cause', 'stop_reason', 'disposition_integrity')}}


def validate_fixture(document, expected_contract=build_context.TEST_CONTRACT):
    """Opt in to authored JSON host-byte fixtures; never use for a live capture."""
    return validate(document, expected_contract, allow_fixture_json=True)
