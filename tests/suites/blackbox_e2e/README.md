# blackbox_e2e

End-to-end tests that treat the runner as a black box. Each case feeds a specimen
into the controller, runs a fresh runner instance, and validates the returned
JSON as a complete, correlated bundle. These scripts are shared and invoked by
the BYOXPC runner suite.

## Invariants

- One specimen launches one runner process and exits after reply.
- Every probe step has sandbox_check and attempt results; step IDs are unique
  and retain their expected order.
- Probe actions are idempotent and scoped under a per-run test root.
- Query answers and attempt observations are checked separately; the checker
  rejects a `deny_signal` or `drift` key.

## How to run

```
./tests/run.sh --suite blackbox_e2e
```

## Pass/fail

A test passes only when the controller output matches the expected evidence
bundle for every step. Failures include mismatched sandbox_check outcomes,
attempt results, or comparison fields.

Both run summaries must report `finished`, including cases with failed attempts.
Independent controls replace either summary with the retired `ok` spelling and
require its rejection without changing the per-attempt evidence.

The checker collects errors across both evidence channels and all returned
steps. An unexpected answer is a failure and cannot suppress validation
of an attempt or a later step. The shell wrappers treat every nonzero checker
exit as a failure.

`validate_run.py` uses `tests/lib/blackbox.py` for envelope, step identity/order,
required evidence fields, scalar types, and explicit prediction/attempt/errno
expectations; `tests/lib/consumer.py` validates the envelope and every
comparison record first. The case files choose the query and attempt
expectations. The helper performs no setup and makes no skip
decisions. The menagerie uses the same checks with its own policy requirements.
Nullable evidence keys remain present; optional attempt `error` text can be
omitted or null.

Missing builds may skip the live cases. Unexpected answers are never
inferred to be host limitations. Any supported host variation must be
expressed as a specific per-step expectation with supporting evidence, and
must preserve the remaining attempt and correlation assertions.

BBX-002's missing-file step explicitly expects `prediction_unavailable` and
an attempted read that fails with ENOENT. As specified in `docs/PolicyWitness.md`,
an unavailable prediction requires `rc=-1`, null `errno` and `filter_type_id`,
and the `query_plan:path_unresolved_at_planning` limitation. Real allow/deny
answers still require an integer filter type. This step is validated normally
and does not skip the case.

## Fixtures

- Case directories: `tests/fixtures/blackbox_e2e/BBX-001/`, `BBX-002/`
- Current checker/comparison input: `tests/fixtures/blackbox_e2e/checker/current/constructed_run.json`.
  It authors ordinary current-contract evidence with hypothetical identities and
  unavailable artifact verification; it supplies no native or signed-candidate credit.
- The menagerie `constructed_missing_path_baseline()` authors missing-path,
  invalid Mach-name and allowed-read facts used by both checker control suites.
- `response25/` and earlier directories retain unmodified historical captures
  and exact requests. Current readers refuse their versions; they are not semantic
  acceptance baselines. Live BBX-001/002 and witness cases supply candidate evidence.

The shared `contract/compiled_profile.json` corpus checks the receipt status
vocabulary, worker producer and before-apply stage. Missing or contradictory
context is refused; unavailable receipts cannot claim capture context. The
Rust reply-admission tests in `controller/src/run_flow.rs` and these consumer
controls read the same independently authored cases; Swift tests construct
their own receipts.

Fresh-write controls construct accepted and rejected native observations beside
the ordinary current-contract model. They require operation-specific metadata,
unattempted-field absence, native errno association and the first actual failure
in call order. Short writes fail without an invented errno; pre-open metadata
remains diagnostic. Combined omissions stay visible. These controls establish
reader interpretation, while `witness_contract/extension_directory` supplies
independent live filesystem effects.

`checker_controls` runs without the app, before the live cases. Its authored current
ordinary envelope passes BBX-001's expectations. Controlled changes must fail:
an incorrect later attempt, a prediction mismatch, both together, both on the
same step, malformed evidence channels, duplicate IDs, and reordered steps.
The hand-reviewed `contract/phase_collection.json` cases append an empty phase
to the ordinary current model, leaving its action evidence untouched.
The consumer and lifecycle oracle must accept compatible failed collections
and reject contradictory status, process, spawn and reap evidence. A row that
records a failed spawn carries the `validator_spawn_failed` summary.
Combined failures must report each independent problem, so changing a skip
to an early failure is insufficient. These controls exercise the checker CLI
without importing its implementation or any production code.

Receipt controls reject unequal policy EOF counts alongside completed worker
execution. A reporting failure may retain contradictory receipt values only
with its failure diagnostics and every comparison omitted; receipt structure
and member types remain required.

Finding-reference controls resolve optional `subject_path` from the whole
retained runner result, for both aggregate and actor-contained issues. They
cover object keys, canonical array positions, the root and present null
endpoints, and reject malformed or unresolvable paths. Separate degraded
neighbors check required query, attempt, path and worker-receipt member types
while retaining values whose ordinary relationships are outside that form's
assessment. The actor subaccount fixtures include each phase's declared
per-actor visit number; their constructed records supply interpretation evidence.

The missing-file control also verifies the unavailable-result contract,
rejects an invented prediction, and proves that an expected unavailable
prediction cannot hide a later attempt failure.

Disposition controls reject missing or malformed worker-exit witnesses and
exercise the actual FIFO case's cleanup with controlled capture outcomes. They
check staging retention, setup failure before launch, metadata and removal
failures, preservation of the primary exception, and refusal of reused evidence.
No worker launches in these controls. Both exact-selection Rust wrappers run
against controlled Cargo output with independently specified test names. They
accept the exact passing selection and reject failures with arbitrary or absent
assertion text, missing/ignored results, zero/wrong/extra-test runs, nonzero Cargo
status after passing results, and build/equipment failures. Assertion-failure
controls use zero Cargo status so per-test guards must establish the failure.
Artifacts retain cleanup receipts, recovery records, wrapper reports and arguments.
The disposition contract's structural self-check and the independent oracle's
self-check also run here: every hand-reviewed example row is reproduced by the
claim tables, a record built from it is accepted, its mutations are rejected with
the expected rule, and the core D-model evaluates totally. These are constructed
controls; they establish interpretation, not live reachability.
The expected-fixture controls accept `tests/fixtures/disposition/current/constructed_deadline.json`
(an authored current two-step deadline model), require only an
unsupported-envelope version error from the lifecycle adapter, oracle and
consumer for a constructed empty frame, and reject named mutations of the accepted
baseline (missing disposition record, request removed while the cause is kept,
exit code beside signal without a conflict,
supported cause replaced by unknown, identical unresolved or swapped step
answers, with or without differing debug indices), each with its expected rule.
The oracle also requires `cleanup_trigger` to be the table image of
`poll_stop_reason`. Three rows keep every claim equal to its own raw field and
change only that pair: `completion` beside `sentinel_deadline`, and an unlisted
trigger beside another unlisted stop reason, are each the single D2
`trigger_derivation` finding; an unlisted stop reason carried unchanged is
accepted.
The same model with its first step renamed to the empty string everywhere it is
carried is accepted by the oracle and the consumer, because ordinary admission
allows one empty step ID; a number, a null or an array as the record's
`step_id` is the single D8 `malformed_record` finding.
The consumer library reports an envelope of another version as `unsupported`
and requires the record beside every worker subprocess.

The menagerie's `validation_controls` also drives this checker CLI. It covers
shared nullable fields, integer/boolean distinctions, malformed envelopes,
step correlation, one shape-allowlist mutation, and combined failures, alongside
each suite's own rules. Optional diagnostic text and expected null errno
values have positive controls.
Paired responses with reordered steps must retain exactly the same step
diagnostics and add only one order error. These controls cover valid evidence
and a moved faulty attempt, comparing diagnostic multisets without pinning a
full transcript or its line order.

## Artifacts

`<run>` is the selected output directory: `tests/out/runs/default` for the
public command, or the explicit `PW_TEST_OUT_DIR`.

- `<run>/suites/<suite>/<case>/artifacts/*` (suite is `blackbox_e2e` when run directly).
- Checker artifacts retain each synthetic envelope, exit status, and diagnostics.

BBX file targets live in unique owned `/private/tmp/pw-bbx.*` directories,
including when the shared scripts run under BYOXPC. The rendered specimen and
`workspace.before`/`workspace.after` copies remain in artifacts; exit cleanup
removes scratch on success or failure. Test correctness does not depend on
Desktop/Documents privacy consent.

The shared checker requires the six-field comparison record, submitted attempt
kind/action and host path provenance on every step of an admitted host reply.
`checker_controls` exercises the consumer directly: an envelope with the
expected producer contracts passes; a foreign string assertion is `unsupported`,
while a missing or non-string assertion is `malformed`, without downstream errors; an unknown key at a recorded path and
a present key of another type are rejected under each shape golden
(`tests/fixtures/contract/envelope_shape.json`, `response_shape.json`);
each limitation outside the vocabulary, a record that contradicts its raw
fields and a `query_first` claim without its chain are rejected; a missing
service produces a client capture with no invocation or host reply; and the ordering of a successful unlink against
its query is read from `order` alone.

The client capture reader takes the retention maximum from its projected
`REPLY_BYTES`. `checker_controls` gives it public captures at that maximum, one
byte over with its prefix, a retained count above the maximum with agreeing
counts and marker, the same count with a contradicting marker, and a short
prefix of an over-length reply. It requires exactly the maximum, marker and
count diagnostics that apply to each, and a truncated envelope that withholds
the host result. These are constructed captures, not observed deliveries.

The consumer binds an envelope's result to the reply its own evidence admits:
`result.normalized_outcome` is that reply's outcome, `result.ok` is true exactly
for `finished`, and `result.exit_code` is 0 for `finished` and 1 otherwise.
Admission is decided from the client capture's complete host bytes and the
producer and compiled-profile gates, never from the result fields or any other
controller-authored field. `checker_controls` starts from a
finished reply and three coherent failed ones, including a `bad_request` and
an unfamiliar outcome. It changes, removes, nulls and retypes each result field
alone and requires exactly that field's diagnostic; changes all three; removes
the result; and combines a result fault with an unrelated record error,
keeping both. Every control matches the complete independently specified
diagnostic multiset, including required structural companions; extra, missing
and duplicate messages fail. Sensitivity controls pass an authored diagnostic
list through the same control path, add an unrelated message, remove a required
message, duplicate one, and restore the list. Their receipts retain each
expected/actual list and the exact missing/unexpected differences.

The consumer also holds one necessary condition of `finished`: no phase carries
a `validator_spawn_failure`, a `validator_subprocess.decode_fault` or a
`validator_subprocess.io_error`. It does not derive which outcome such a phase
selects. `checker_controls` adds a decode fault, an I/O error, both, and a
failed spawn to the finished model and requires exactly one diagnostic per
phase and fault; the same evidence under `validator_decode_failure`,
`validator_no_reply` or `validator_spawn_failed` is accepted.
A reply retained after a compiled-profile refusal, an absent
reply, a rejected capture, a failed delivery and a host-byte diagnostic each
produce no result diagnostic whatever the result says, and a foreign producer
remains one version error. A projected record that differs from the captured
bytes is reported, and the result still answers to the bytes. Removing the
controller's assessment leaves the relationship in force. The consumer does
not restate the controller's collection-capacity gate, so a reply refused for
capacity alone is outside what it reads and would be reported as inconsistent.
These constructed controls do not establish native production of that case.
The public rule selects success from the admitted host outcome independently
of controller integrity findings; the controls verify that relationship.

Constructed client controls independently check contract-first
admission, ordered reservation attempts, bounded observations, exact base64
host bytes, invocation without replay, and transport/host separation. Rejected
or incomplete client frames project unknown submission. These controls author
a rejected capture as an object under the fixture option; live validation
requires the raw retained bytes the controller emits. Clock failures preserve earlier readings without
inventing missing times. Empty received host bytes differ from no reply, and
delivery failure takes precedence over a captured response. Host-record
mutations explicitly encode their authored record into its carrier; transport
negative controls preserve the contradictory bytes, counts and state being
tested. Constructed controls establish interpretation, not live execution.

Constructed policy-check captures cover the same current helper admission gate
as the controller. Rejected parsed payloads remain unchanged and opaque under
`invalid_reply`; wrapper fields still receive shape checks. Admitted helper
envelopes receive current-shape checks and must agree with the capture's copied
outcome, including unfamiliar outcomes. An admitted import inventory must carry
a boolean `unfollowed_imports`: true and false are accepted, and an absent,
null, string or numeric value is rejected; the null inventory of a refused
input is accepted. Foreign producer contracts and malformed replies
are constructed inputs, without historical helper fixtures or schema readers.

Lifecycle projections select only execution diagnostic fields.

The independent actor-account corpus checks fixed setup cells, primary and
cleanup failures, application bases, sealed versus instrumented equipment,
static/live entitlement requirements and source-owned termination gates.
Its projections are subaccount inputs rather than full wire-valid replies;
Rust/Python validators and Swift pure DTO helpers own that scope. Ordinary
fresh-read controls retain byte-count/content and read/stat/close evidence checks.
Fresh-write controls retain operation-specific call order and first-failure rules.
The lifecycle oracle preserves validator owner/PID and ordinary action claims.
Constructed mutations establish interpretation, not native effects.

Phase collection controls reject mistyped containers, ordering and disposition
values without treating them as absent. An empty spawn-failure object is rejected
by the full consumer's required-field checks; the separate lifecycle oracle checks
claim consistency and does not certify that object's complete shape. Rust unit
and assembly controls pin the same claim boundary, optional absence and preserved
observations in the public projection, including degraded reporting-failure replies.


`comparison_controls` exercises `tests/lib/envelope_compare.py` through its CLI
using the checked-in live envelope and constructed mutations. It runs offline
without a built app or migration output. Changed commands, flags, timeouts,
request arguments, argument order and list lengths must fail. Executable
relocation and service renaming require matching envelope provenance. The
absolute `--deadline-ticks` value may vary only in the current argument shape
as a positive UInt64; its flag and placement remain fixed. Capture timing,
reservation identities and hashes may vary, while admitted host bytes must
decode exactly to the separately compared host result. Predicate changes must retain the same filter apart from the recorded
worker PID. Structural controls reject missing empty containers, added fields,
container and scalar type changes, and missing or null volatile values. Each
control retains its inputs, report and diagnostics; negative controls must
reach comparison and name the expected difference, rather than merely fail
schema validation.

`native_comparison_controls` exercises `tests/lib/native_compare.py exe`
through its CLI with a tiny program compiled by the macOS SDK clang. An
identical copy compares equal. Byte-level edits to the Mach-O load commands
that leave the code untouched must each be named: a changed dynamic-library
version and a changed library name as `dylibs`, a changed platform minimum
version as `build_version`. A larger program differs by `__TEXT,__text`
section size, and a program importing `sandbox_check` fails the host's
no-sandbox-imports requirement. It needs clang but no app or signing identity.

Authored host-record controls retain their JSON fixture bytes explicitly. Their
reader calls use `validate_fixture` or `--authored-json-fixture`; ordinary live
validation requires the porcelain binary host bytes. The opt-in changes only
fixture byte admission, not semantic assertions or version gates. Direct client
captures are decoded independently from their retained binary stdout.
