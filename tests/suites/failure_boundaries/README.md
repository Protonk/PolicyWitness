# Observer boundaries

`admission` exercises all twenty capacity checks through the signed CLI: the
nine worker shared-memory bounds, five host-only plan fields
(`sandbox_check.operation`, `sandbox_check.filter.value`,
`sandbox_check.filter.kind`, `attempt.kind` and `attempt.action`) and six
top-level strings (`specimen_id`, `run_kind`, `policy.format` and three
executable paths: the request block's `worker_executable_path` and
`actor_equipment_executable_paths`, and the `validator_executable_path` test
control submitted with `test-input run`), all refused with the same record.
The host names a refused control as `_test_overrides.validator_executable_path`.
Every byte-limited field has exact, over, multibyte-exact and multibyte-over
controls; counts have exact/over controls. Refusals assert the same structured
host record, offending identity, units, absence of both children and an empty
`steps` array, and that the refused string appears nowhere in the reply: a
refused step ID is named by `step_index` alone, a refused key by field alone,
and a refused top-level string is replaced or dropped. Accepted boundaries
require actual child completion, except the at-limit format, unknown plan
labels and seam paths. Those pass capacity admission, then fail meaning
validation as `bad_request` or produce their own spawn/dlopen outcome.
For policy source, both EOF receipt counts must equal the measured UTF-8 input at
capacity. Ordinary and indexed actor one-over refusals lead through the signed
help command to the maximum and unit in the admission table.
Two precedence controls submit an oversized step ID beside an empty operation
and beside a duplicate ID: capacity is refused before meaning validation.

`validator_frames` uses checked-in transcripts for valid replies followed by
invalid UTF-8, incomplete allow/deny, a valid unfamiliar diagnostic, and an
unfamiliar record that carries `rc` 17 and `errno` 5. The step keeps that
record's `rc` and `errno` with `native_rc` null, an `error` outcome and
`unestablished` order, and the raw record keeps its own outcome. File
contents independently establish completed attempts. Rejected bytes are checked
against bounded host context; only valid preceding records may supply predictions.
`validator_association` tests duplicate/unexpected IDs and mismatched operation/filter type/value through the same route.

`validator_empty_step_id` holds the receiver's rule for an allow or deny
record's `step_id`: any string, including the empty one. Two requests that
differ only in `step_id`, `"s"` and `""`, read `/etc/hosts` under an
allow-default policy with the shipped validator. Both must exit 0 `finished`
with one accepted `allow` record carrying that identifier, no association
issue, `native_rc` 0, a completed attempt and `query_first`; the consumer and
the lifecycle oracle must accept both envelopes. Two transcripts answer the
three-write plan `first`, `middle`, `last` with a third allow whose `step_id` is
null or empty. Null is a `structure` decode fault with two accepted records and
`validator_decode_failure`. The empty string is an accepted third record that
no step names: `missing_id` for `last`, `unexpected_id` for the empty
identifier and `validator_unavailable`, with no decode fault. In both, all
three files change and the first two predictions keep `query_first`. A request
with two empty identifiers is refused as `duplicate_step_id` with no child.
All five rows run and their problems are reported together in `rows.json` and
the assertion log.

`validator_overlong_request` submits an operation of 65536 bytes between two
valid path-filter queries. Query admission refuses it before any process work:
the record names `sandbox_check.operation` on the middle step, the reply carries
no steps, no child exists and the target files keep their original contents.
Retained serialized NDJSON shows the middle line would have exceeded the
validator's line cap, and the largest admitted probe (63, 127 and 511 bytes,
every byte escaped) is measured to stay far inside it. The exact cap, the C
guard's null-ID diagnostic and drain/recovery remain owned by the native
`runner_abi_layout` boundary; the CLI can no longer reach them.
`validator_removed_target` uses the real validator and a completed unlink to
check that the join uses the submitted query even when a path no longer resolves.
Mixed and all-excluded create plans keep their pre-attempt exclusion decisions.
`validator_control_characters` writes three files whose names and step IDs carry
U+0001, backspace, escape and U+001F, which Foundation sends to the validator as
`\uXXXX` escapes. The real validator must decode them, check the exact path and
echo them escaped: every prediction is `allow` from the validator, every
record's raw line is strict JSON without a raw control byte, association is
clean and every write completes. The native `runner_abi_layout` boundary owns
the parser controls, including surrogate pairs and malformed escapes.

`fallback_helper` observes the shipped helper's separate 4 MiB admission refusal.
Rust tests separately check startup-note forwarding without fabricating an XPC
loss. Swift driver tests cover failed kill/reap, abnormal disposition, delayed
multibyte pipe writes, malformed/empty replies and competing I/O/decode faults.
These fixtures establish receiver handling, not claims about normal validator
behavior or policy causes. See the failure routing inventory for acceptance.

Admission also checks pairs of invalid top-level, block and control fields
through the CLI, preserving a write target and requiring a refusal below 4 KiB:
nine of the ten pairs among `specimen_id`, `run_kind`, `policy.format`, the
worker substitution and the validator control. The tenth, the worker
substitution with the validator control, is not submitted: a request block
admits only the first and the controls only the second, so no CLI or XPC
submission carries both. The direct orchestrator controls in
`QueryAdmissionTests` hold that pair's bounded, sanitized refusal on a
constructed record; they are not CLI or XPC coverage of the combination. Tests
inspect decoded string values so JSON escaping cannot hide a repeated value.
Native-string NUL cases place a valid write before the invalid step and require
no file effects, no children and `nul_bytes` against maximum zero. The
validator control's NUL is submitted through `pw-runner-client`, whose controls
object can carry one; no command-line argument can. Direct Swift
controls vary rejected input sizes and compare service/direct refusal encoding.
The native validator corpus covers raw and escaped Unicode, malformed UTF-8,
control bytes, surrogate pairs, raw NUL framing and recovery after each failure.

The admission case also starts from `example extension`, copies the refused fields for the delivery name, attempt target, query value and issue path into `help run`, and submits the repaired specimen. For each refusal it joins `request_failure.path` with dots and requires the same help answer as the field. An oversized termination-dependency actor ID leads to its actor ID inventory row. The case looks up a concrete spelling for every declared admission pattern and checks the destination and each matching inventory row.

For each of issue, transfer, consume and release, the case distributes one more action than the allowance across phases. Both the host and the controller must locate the submitted `phases` array. The checker recounts the named operation there and compares it with `admission_failure.actual`. All four refusals precede actor launch. For issue, the checker follows the reported field through help to its inventory row, removes one unused issue and runs at the bound. Alice must read the same file bytes as in the original example and Bob's fresh read must still fail.
