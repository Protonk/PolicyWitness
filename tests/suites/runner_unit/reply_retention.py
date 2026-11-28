"""Read one retained-reply envelope at, one over or one retained byte above the maximum.

The Rust replay admits a Swift capture frame through production stdout
admission and orchestration and writes the resulting envelope to stdin. The
frames are constructed captures, not XPC deliveries. Expectations come from
this reader's REPLY_BYTES and an independent regeneration of the payload, never
from the controller's labels. One JSON disposition line goes to stdout.
"""
from array import array
import base64
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tests/lib'))
from runner_client_capture import (REPLY_BYTES, _raw_rejection_admission, admitted_host_reply,  # noqa: E402
                                   host_reply, validate_capture, validate_client)

CONTRACT = 'test:policy-witness'
MAXIMUM = 'capture.runner_reply retained count exceeds the retention maximum'


def payload(count):
    """Byte i is byte i % 4 of the little-endian 32-bit i // 4."""
    words = array('I', range(count // 4 + 1))
    if words.itemsize != 4:
        raise AssertionError('array I is not 32 bits')
    if sys.byteorder != 'little':
        words.byteswap()
    return words.tobytes()[:count]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    name, length = sys.argv[1], int(sys.argv[2])
    envelope = json.load(sys.stdin.buffer)
    client, runner, result = envelope['data']['runner_client'], envelope['data']['runner_result'], envelope['result']
    problems = []

    def require(condition, message):
        if not condition:
            problems.append(message)

    expected = payload(length)
    record = dict(name=name, reader_maximum=REPLY_BYTES, input_bytes=length, input_sha256=digest(expected),
                  client_errors=validate_client(client, runner, CONTRACT),
                  transport_admission=client['transport_admission'], outcome=result['normalized_outcome'],
                  exit_code=result['exit_code'], host_result_present=runner is not None)
    require(record['client_errors'] == [], 'client projection: ' + '; '.join(record['client_errors']))
    require(runner is None and admitted_host_reply(client, CONTRACT) is None, 'a host result was admitted')
    require(result['ok'] is False and result['exit_code'] == 1, 'expected ok false and exit 1')
    transport = client['transport']
    if name == 'retained_above_maximum':
        raw = base64.b64decode(transport['data_base64'], validate=True)
        status, errors = _raw_rejection_admission(raw, CONTRACT)
        record.update(raw_frame_bytes=len(raw), raw_frame_sha256=digest(raw), reader_admission=status, capture_errors=errors)
        # Counts agree and the marker is false: the maximum is the only fault.
        require(status == 'malformed' and errors == [MAXIMUM], f'expected only the maximum rejection: {errors}')
        require(set(transport) == {'format', 'data_base64'}, 'rejected capture is not retained as raw bytes')
        require(record['outcome'] == 'malformed_runner_client', 'expected malformed_runner_client')
        require(length == REPLY_BYTES + 1, 'fixture is not one retained byte above the maximum')
    else:
        errors = validate_capture(transport, CONTRACT)
        reply = transport['runner_reply']
        retained = base64.b64decode(reply['data_base64'], validate=True)
        kept = min(length, REPLY_BYTES)
        record.update(capture_errors=errors, bytes_received=reply['bytes_received'], bytes_retained=reply['bytes_retained'],
                      truncated=reply['truncated'], retained_sha256=digest(retained),
                      retained_is_input_prefix=retained == expected[:kept],
                      runner_reply_error=client['runner_reply_error'])
        try:
            host_reply(transport, CONTRACT)
            record['host_bytes'] = 'decoded'
        except ValueError as error:
            record['host_bytes'] = str(error)
        require(errors == [] and client['transport_admission'] == 'accepted', f'capture not admitted: {errors}')
        require(reply['bytes_received'] == length and reply['bytes_retained'] == kept == len(retained),
                'received and retained counts disagree with the input and maximum')
        require(reply['truncated'] is (length > REPLY_BYTES), 'truncated marker disagrees with the input length')
        require(record['retained_is_input_prefix'], 'retained bytes are not the input prefix')
        require(retained != expected[1:kept + 1], 'payload does not distinguish an offset window')
        require(isinstance(client['runner_reply_error'], str) and client['runner_reply_error'],
                'host bytes without a host result lack a diagnostic')
        if name == 'at_maximum':
            require(length == REPLY_BYTES and not reply['truncated'], 'fixture is not at the maximum')
            # The payload is not a host frame: capture admission and host decoding are separate.
            require(record['host_bytes'].startswith('host reply bytes are not admitted porcelain'), record['host_bytes'])
            require(record['outcome'] == 'malformed_runner_response', 'expected malformed_runner_response')
        else:
            require(length == REPLY_BYTES + 1 and reply['bytes_received'] != reply['bytes_retained'],
                    'fixture is not one byte over the maximum')
            require(record['host_bytes'] == 'host reply bytes are truncated', record['host_bytes'])
            require(record['outcome'] == 'runner_reply_truncated', 'expected runner_reply_truncated')
    record['problems'] = problems
    print(json.dumps(record, sort_keys=True))
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
