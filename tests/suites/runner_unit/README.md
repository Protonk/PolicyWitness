# runner_unit

Swift unit tests for the `PWRunnerCore` library — small helpers and
classifier branches, live worker/validator drivers, and host lifecycle observations.

`client_session_controls` separately compiles the production client session and
its shared wire sources with controlled connections and clocks. It exercises
acquisition limits, late callbacks, the grant/deadline boundary and the
irreversible submission decision without requiring live XPC. Its source hashes,
compiler invocation and product hash are retained; compiled products stay in
case scratch. Live reservation loss and independent effects remain BYOXPC work.

`PhaseProtocolTests` checks eight held arrivals against independently observed
unlink effects, fresh planning and fresh validator processes, stale/future
release refusal, interrupted later collection and aggregate exhaustion.
It also runs the phase collection fixture through the full reply encoder,
rejecting contradictory evidence while preserving failed collection states.
`ValidatorEvidenceTests` checks exact/over frame, record and UTF-8 scalar bounds,
and real stream cutoff with retained complete evidence. Typed dense companions
exercise ordinary, exec and fresh-write evidence on all 256 slots through
reporting admission and the binary writer. The independent Python reader checks
their public projection and records its size separately from conservative actor
component allowances. Those constructed populations do not establish a maximum
for every binary reply or a native execution footprint.

`ReservationAdmissionTests` sizes its reply-retention controls from the compiled
`PWRunnerTransportLimits.runnerReplyBytes`. The producer boundary captures
distinguishable payloads one byte under, at and one byte over the maximum and
requires the retained bytes to be the input prefix. Three client captures are
then written to case scratch through the production reply capture and binary
encoder: one at the maximum, one a byte over, and one constructed with a
retained count a byte above the maximum that agrees with its received count and
marker. `reply-retention/swift.json` records their lengths and digests, and
`maximal-capture.json` the encoded size of the field-complete capture. The
registered Rust replay admits each frame through production stdout admission,
assembles its envelope through orchestration and writes it to the independent
reader, one frame at a time. Expectations come from each reader's own constant
and a regenerated payload. Both readers admit the capture at the maximum and
withhold a host result, because the payload is not a host frame; the large
valid host frames are the dense receipts above. One byte over, both readers
admit the prefix with distinct counts, the outcome is `runner_reply_truncated`
with exit 1 and the prefix remains in the capture. Both readers reject the
retained count above the maximum with only the maximum diagnostic.
`reply-retention/readers.json` records each disposition and compares the
maximal capture with the controller's frame and stdout budgets. These are
constructed captures between the retention maximum and the frame limit; they
are not XPC deliveries, and the frames are removed after the replay passes.

`ReaderCorpusTests` retains constructed typed replies and a host judgment before
encoding, including refused neighbours. The registered Rust replay reads those
same frames, preserves the reply through envelope assembly, and records semantic
findings, worker projections, outer result and exit. An independent Python frame
reader compares its canonical projection and applies the general consumer,
ordinary actor/extension readers and retained-lifecycle oracle at their separate
scopes. A row may state the host's and the consumer's expectation separately
where the readers divide by design, and a projection expectation that the
Python replay compares with the Rust-assembled diagnostics.
`reader-corpus/{swift,rust,python}.json` records those judgments. The shared
constructed-account builder gives each ready worker scope it creates the setup
cells a worker publishes before a ready decision and, when the plan requires
authority, gives each actor a host region marked ready with no operation cells;
a document that replaces those scopes keeps its own. JSON-only
null/type controls separately expose Rust's test-only optional normalization;
they carry no Swift judgment. These controls establish reader behavior over
constructed records; the existing live actor receipts supply native producer
evidence. The real oversized-text writer refusal's emitted minimal frame and
small failure receipt also pass through this route, carrying distinct producer
provenance beside the separately constructed minimal-form control.
Every application state/basis pair has a full-reply positive built
through the production assembler and resolver, an adjacent incorrect assessment,
and retained source observations. Terminal pre-apply and failed-apply contexts
also check contradictory applied flags. The corpus records constructed reader
evidence; native occurrence of each context requires separate observations.
Two lifecycle rows start from the ordered ordinary baseline, which carries no
lifecycle-oracle finding and a `clean_exit`, `valid` projection: one deletes the
`final_status` claim and one sets its value to 17 beside raw exit 0. Host
reporting rejects each; Rust admits each while its projection withholds the
disposition as `invalid` with `malformed_record` or `invalid_claim`; the
consumer accepts each; the lifecycle oracle reports D8 or D1; the outer result
stays `finished` with exit 0. A row reporting `unestablished` for an eligible
record with the complete chain is accepted by the host and by Rust with a
`valid` projection, and the consumer's order rule rejects it.
Ordering controls distinguish the producer's internal apply status from its
carried application flag and protocol violations. A forced order claim with a
retained violation refuses; deliberately erasing the violation exposes the
recipient's evidence limit. An applied actor with only its setup declaration
changed to `unapplied_declared` must refuse ordinary reporting and retain that
conflict without comparisons in rich degradation. General actor identity checks
own this refusal; the extension subreader has an explicitly separate expectation.
Seven association rows spell a request's step identifier and filter value and
its validator records separately, in NFC, NFD and with U+212A for `K`. Each
carries its expected issues, result source, order and outcome in UTF-8 hex, which
the Python replay compares with the decoded reply. A byte-identical record is
associated with `query_first`, including for a request spelled in NFD; a
canonically equivalent record with other bytes yields `missing_id` with
`unexpected_id`, or `query_mismatch`, an `unestablished` order and
`validator_unavailable`; beside a byte-identical record it is an unexpected
identifier. The host, Rust and Python readers must each accept every row.
`OrderingTests` holds the same rule on `eligibleOrderedStep`,
`validatorAssociationIssues`, the reported issue keys and the worker slot join.
Three `ActorReplyTests` rows run one actor with the shipped worker, replace the
identifier in its collected slot and assemble the reply: a byte-identical
identifier keeps the worker result; an unrelated one and a canonically
equivalent one with other bytes each leave the step without a slot, and
reporting validation must accept each reply as assembled. The replacement is
constructed; no shipped worker rewrites its slot.

## Invariants

- Runs the `PWRunnerCoreTests` executable target defined in
  `runner/Package.swift` via `swift run --package-path runner`.
- Uses a hand-rolled TestKit (no XCTest), so the suite works under
  Command Line Tools without full Xcode.
- `PWRunnerCore` is built with `-enable-testing` so tests can
  `@testable import` it; production builds via `build.sh` are unaffected.
- `HostOutcomeClassifierTests` covers the host's interpretation of
  constructed worker results; `runner_c_worker_harness` owns the real-worker
  `compile_failure` case. `ComparisonEvidenceTests` reads every row of
  `tests/fixtures/comparison/matrix.json` through `comparisonEvidence(...)`
  and pins the limitations vocabulary and host path provenance at the
  producer. The host never touches libsandbox, so no Swift test stubs it.
- The fast CWorker per-exec deadline diagnostic remains here; process-group
  cleanup, output retention, and plan continuation are covered through the
  public CLI by `runner_exec_lifecycle`.
- `ExecObservationTests` constructs typed observations for ordinary-reply
  refusal and degraded evidence retention. Corresponding authored cases in
  `tests/fixtures/contract/exec_observation.json` run through Rust disposition
  admission and the independent Python consumer.
  Missing metadata stays unknown; successful signalling with unconfirmed reap
  remains valid. ABI fixture modes separately pin publication gating and
  reporting failure for malformed present payloads, including stream count
  pairs the worker cannot produce, and the text and counts composed from
  constructed stream bytes read through the slot. Stream count relations and
  the presence of the text are refused at typed reporting admission; the
  relation between a text and its counts is the Python consumer's.
  `ExecStreamTextTests` gives the host's stream composition constructed stored
  bytes and received counts directly: NUL, the allowance boundary, overflow
  cuts inside two-, three- and four-byte characters, replaced bytes, and a
  child's own marker characters. `CWorkerTests` checks the
  signed producer's ordinary, nonzero, deadline and pre-spawn results.
- Exec-child environment and descriptor isolation are covered by
  `runner_exec_inheritance`, with explicit child observations and controlled
  worker launch resources.
- `CWorkerFinalWaitTests` separates final publication, pipe notification and
  owned reap with gated ABI children. It covers one and two phases, publication
  before delayed exit, early hangup, absent/unusable pipes, late ready-write
  EPIPE, an interrupted wait, deadline and clock failure. Short sleeps are
  recorded separately before and after the exit grace's first wait: the final
  wait takes none when the exit notifies it, while the grace may take settle
  sleeps when the hangup precedes reapability, which one control forces by
  withholding two reap samples. These are decision and ownership controls; native performance and restrictive-profile operation
  require the signed-app checks.
- `DispositionResolverTests` drives the disposition resolver against fixture
  publications (`started_attempt` with two slots, `skip_publication`'s real D5
  conflict) and constructed outputs (B2 to B6, C3, C4, D1, and an absent slot
  after terminal progress before its step, which is `not_reached` with an
  unresolved `slot_unavailable` result), checks encoder
  integrity and degradation of a record that contradicts its basis, and
  compares the Swift spellings and the resolver's answers with
  `tests/lib/lifecycle_contract.py` (every hand-reviewed example row).
- `PathDiagnosticsTests` has three cases, none a rejection. A composed parent
  path or firmlink substitution longer than the realpath buffer stays within
  the maximal reply bound. All nine combinations of query and attempt path
  states (equal to the input, a canonically equivalent spelling with other
  UTF-8 bytes, unknown) are encoded into binary receipts, which
  `porcelain_replies.py` decodes to require exact UTF-8, compaction of only the
  byte-equal form, the explicit null and the `same_as_input` order. Host
  resolution follows the leaf, resolves the parent and skips non-path attempts.
  `tests/fixtures/contract/path_diagnostics.json` is read only by the Python
  consumer controls of `blackbox_e2e/checker_controls`, which classify each
  accepted and rejected row with the path-form reader and with full document
  validation. CLI integration separately checks native Unicode realpath
  spelling through the signed app.
- `ServiceAdmissionTests` separately checks validator selection inside nested
  and standalone bundles, including absent/non-executable local files and
  executable app-level decoys, then observes service default/override precedence.
  `OrderingTests` retains actual selected-path/return-code spawn receipts and
  encoded replies for missing and non-executable local defaults. Excluded-query
  controls independently observe an attempted file creation with zero validator
  launches; an earlier worker spawn refusal likewise creates no validator fact.
  These controls use the existing lifecycle worker, not a sandboxed specimen.

## Success criteria

`ActorEquipmentTests` checks inventory/path binding, independently bounded
readbacks, per-actor requirements and live inspection eligibility. Real
filesystem symlink/directory/nonexecutable controls use an injected valid seal
to isolate path refusals. False, absent and unreadable inspection records remain
constructed controls. Four separate Security-call seams exercise the actual
failure branches and retained call prefixes; they do not claim native platform
outages. Signed artifacts and public mixed equipment are checked separately by
preflight and BYOXPC cases.
`ActorSchedulerTests` separately requests an owned worker's departure after
usable setup, observes its actual native reap, and checks that its later
equipment inspection callback and all scheduled activation remain unreached.
This establishes exit-before-inspection suppression, not a Security lookup
against a reused or reaped PID. Deterministic clock/ownership substitutions
remain separate controls.

- The test executable exits 0 and its final stdout line matches
  `^\d+/\d+ tests passed$`.

The porcelain reply controls retain normal, evidence-preserving and minimal
binary receipts. The independent Python reader compares the decoded normal
receipt with an authored fixture exactly: an authored null requires a present
null, a projected key the fixture lacks fails, and three refused neighbours
exercise that comparison. It also checks retained facts, interrupted prefixes, explicit lifecycle absence and exact UTF-8
path presentation. Typed shape companions feed the public shape golden.
Constructed omissions of polling-stop and collection-basis observations also
pass through the production resolver and encoder, at ordinary and actor
subprocess paths. The reader corpus checks both normal and retained degraded
forms, their exact `unresolved`/`not_recorded` claims, and independent rejection
of wrong reason types and unknown keys. These companions cover documented
fallbacks; the current live driver supplies both observations.
`porcelain-replies/replay.json` records the result; `porcelain-dense/sizes.json`
separates observed 256-step binary/public sizes from conservative JSON component
allowances. Two dense exec receipts hold every stream text at its 1,023-character
maximum: control characters, the largest JSON form, and U+FFFD, the largest
binary form at three bytes for each retained byte. The authority-setup allowance belongs to this test-side presentation
calculation; it is not a runner admission limit. Neither size account proves a
global binary maximum. These are constructed reporting controls; native endings and actual pipe interruption have separate
cases. Compilation uses two jobs and SwiftPM intermediates remain in case scratch.

## System sleep

Host and worker allowances count system sleep. TestKit reads
`CLOCK_MONOTONIC_RAW`, which counts sleep, and `CLOCK_UPTIME_RAW`, which does
not, around every case. A case during which the system slept at least 1 ms
gets a separate line after its `ok` or `FAIL` line,
`system slept N ms during this case`; its outcome is unchanged. When a failure
overlapped sleep, the executable prints `K of N failures overlapped system sleep`
before its summary, and the wrapper adds that count to its failure message.
Such a failure is not product evidence.

`sleep_record_controls` builds a disposable package containing only
`TestKit.swift` and drives it with substituted readings: awake, slept,
sub-millisecond and uptime-ahead cases, passing and failing, then the real
clocks. The `ok` and `FAIL` lines stay exact, sleep lines and the count appear
only where the readings show sleep, and the patterns the wrapper and the
mutation controls read keep their meaning. It requires Swift and does not use
the signed app; its package, output and results remain under
`artifacts/controls/`.

## Fixtures

- `tests/fixtures/worker_lifecycle/worker.c` is built by the wrapper with clang.
  It publishes controlled ABI payloads without applying a sandbox. The real
  host driver records completion followed by abnormal exit, cleanup kill, and
  failed/interrupted OS calls. Tests encode the assembled subprocess fields and
  independently clean up children left by fault controls. This is host coverage,
  not sandbox attribution or real C-worker publication coverage.
- Required real-worker deadline/grace and polling-reap controls use the signed
  app selected by `PW_APP_DIR` (default `dist/PolicyWitness.app`). Missing required
  equipment fails. The wrapper also rejects internal `SKIP` or `FAIL` lines
  before crediting the summary.

## Artifacts

`service_admission_controls`, `sleep_record_controls`, `host_setup_controls`,
`launch_descriptor_controls`, `host_setup_oracle_sensitivity`,
`exec_reader_mutations` and `reaped_ack_mutation` build their disposable Swift
packages under case scratch. They retain sources, logs and `build-receipt.json`
files naming the final product's path and SHA-256, but finalization removes
SwiftPM intermediates and products for every outcome. Each oracle-sensitivity
variant gets its own scratch directory and receipt. Successive builds of one
package retain incremental state until the case finishes; their receipt names
the final variant's product after retaining and checking its output.
Sleep-record controls likewise save stdout and check outcomes before recording
the build. Host setup and launch-descriptor controls need the product path
before execution and record it at that point. All queries use the same Swift
command as their producer's builds, including the `xcrun` prefix where used.

`build_receipt_controls` uses constructed layouts without Swift or the app.
It accepts a valid product and rejects a missing product, a package `.build`,
a product outside scratch, scratch inside output, and scratch outside the case
boundary with separate diagnostics. Its deliberate fixtures live in scratch;
only results remain in artifacts. A constructed launcher records forwarded
arguments while a failing `swift` on `PATH` detects unintended command fallback.

`<run>` is the selected output directory: `tests/out/runs/default` for the
public command, or the explicit `PW_TEST_OUT_DIR`.

- `<run>/suites/runner_unit/<test_id>/artifacts/pwrunner_core_tests.log`

- The same artifact directory retains `worker-lifecycle-fixture` and
  `lifecycle-fixture-build.log`; lifecycle tests write each subprocess record
  through the binary writer and check its frame prefix.

## Run

```
./tests/run.sh --suite runner_unit --suite runner_c_worker_harness
```

Requires Swift, clang, Cargo and a signed app. The catalog declares the app
requirement for `runner_unit` itself, so the dispatcher records its integrity.
The wrapper builds the lifecycle fixture, whose builder fails unless every
output's first exec exits with its recorded status, and exports its path.
For direct SwiftPM execution, first run
`tests/fixtures/worker_lifecycle/build.sh <output>` outside the inspected app
and export that executable path as `PW_LIFECYCLE_WORKER_FIXTURE`. Direct
execution omits the wrapper's result checks and Rust reader replay below.

`WorkerEvidenceTests` requires the lifecycle builder's companion producers. It
checks actual C-main publication for controlled parameter/apply failures, open
numeric codes, publication validity, late completed slots, missing predictions,
memory-only text under deny-default, mapping failure and broken-policy-pipe
partial output. Failed-kill controls independently reap their owned fixtures.

`ValidatorEvidenceTests` checks strict byte-frame/record decoding and actual
validator driver cleanup. The shared `ChildProcessCalls` test boundary changes
only kill/wait observations. The `.validator` fixture is built beside the worker
fixture, outside the app; tests fail when it is absent and own independent cleanup.

Required worker/validator equipment failures throw `TestFailure`; they do not
return as passing cases. The wrapper also rejects any internal `SKIP` or `FAIL`
line before crediting the summary. Missing fixture environment is a normal
reported failure, not a force-unwrap crash.

`DiagnosticTransportTests` compares direct ABI decoding with independent JSON
inputs for two unfamiliar codes, passes the typed evidence through the binary
writer, then checks structural publication gates. Its validator control
preserves both unfamiliar diagnostics and a known UTF-8 decoder fault through
the subprocess builder and binary writer. The CLI
transport witness separately exercises C publication and client/controller
forwarding; these unit inputs do not establish native failure attribution.

`ExperimentalSubmissionTests` decodes experimental submissions and sends them
through the service object with orchestration observed, not run. A controls
object must give the request the ordinary call decodes from the same block,
for each control, for 64-bit extremes and for null and empty members; each
unknown, unselected or mistyped member and each container fault must be
refused at its stated code under `_test_overrides`; a request block with any
member must be refused while the ordinary call still decodes it; the contract
and request must be decoded first. Through the service, the experimental call
must admit once and echo its controls, an empty object must echo as empty, a
refusal must consume the host with no orchestration, and the validator
control must keep the path bound, the NUL refusal and the withheld echo that
the request block has. The client session controls show that controls select
the experimental call, once, with both byte strings unchanged.

`ServiceAdmissionTests` checks host-wide reservation admission and owner-only
retirement. `service_admission_controls` introduces per-connection slots and
nonowner refusal exits separately in a disposable source copy; each must cause
its specific assertion failure. `ReservationAdmissionTests` covers lease expiry,
connection binding, stale callbacks, bounds and maximal capture size.
`PolicyTransferTests` checks real stalled/draining pipes, partial and interrupted
writes, zero progress, clock loss and failed cleanup, and joins the host's
transfer timeout to the shipped worker's length refusal of a truncated delivery
(the EOF receipt beside the write counts, `runner_failed` by precedence, reaped
by its own exit), rejecting fabricated kill, exit and receipt variants. Its
actual encoded replies are replayed through Rust assembly and the Python
consumer by the wrapper, including an evidence-preserving reporting failure
with a contradictory receipt. Constructed controls accept a receipt interrupted
before comparison and reject unequal counts beside later worker execution.
`WorkerEvidenceTests` also drives the production read-error branch with a closed
policy descriptor, requiring native failure evidence and no EOF receipt.
`WorkerClockTests` runs the lifecycle fixture's clock companions (production C
main with one substituted continuous-clock boundary) through the real driver:
clock-setup refusals during and after policy delivery (published operation 12,
exit 12, no receipt, application or `done`), and, through production
orchestration with the shipped validator, a phase-2 sample refusal and a
phase-2 expiry that keep phase 1's chain and phase 2's open collection, a
rejected exec sample that refuses phase 2 by provenance with independent
confirmation that the killed child is gone, and an exec arithmetic refusal
after which phase 2 releases and acts. Phase-2 injection uses a bounded fixture
handshake with the validator-launch hook, exercised with prompt and delayed
authorization; fixed sleeps do not establish collection order. Missing receipts
and stale gates fail explicitly, and withholding authorization confirms fixture
timeout and driver reap without a fabricated timing failure. Gate receipts are
retained beside the replies. Both authorization schedules' encoded replies are replayed
through Rust assembly, the Python consumer and the lifecycle oracle by the
wrapper's `clock_readers` step. These replays are ignored in standalone Cargo
runs because they require those fresh driver receipts; they are mandatory in
the default `runner_unit` case.

`CompiledProfileCaptureTests` constructs receipt bytes independently of the
reader. Swift checks typed producer/stage admission; the authored
`contract/compiled_profile.json` cases exercise Rust and Python readers. Encoding also refuses
context on unavailable receipts. Changed selected bytes or consumed inputs must change their digests;
padding, unselected bytes and parameter-pair order must not. Corrupt identity,
extent or integrity fields, failed application and incomplete/abnormal worker
completion withhold the bytecode; each asserts its reason and a receipt
carrying only status, reason and worker PID, naming all nine reasons. For each
pair of adjacent conditions, two faults assert the earlier condition's reason.
A known-answer parameter digest is shared with the C capture controls. The
[ABI suite](../runner_abi_layout/README.md#compiled-object-capture) separately
checks the C capture helper against constructed objects.

`ExtensionEvidenceTests` validates the shared authority setup, application and
gate evidence. Actor authority controls inspect full buffer erasure and preserve
unknown-quiescence storage, while actor scheduler controls independently observe
owned reap before dependent collection and keep a timed-out gate closed after
final cleanup, with no reap reference in the gate and the cleanup reap's capture
ordinal after the gate's. Injected wait errors cancel the schedule as
`unresolved_termination` when the child stays unreaped (ECHILD) and as
`ownership_lost` when another error is followed by a reap. An actor whose
launch the spent setup allowance no longer covers is `setup_timeout` with no
PID. A published ready setup decision whose raw actor or required word differs
from the session's records `setup_association_mismatch`.

The combined-phase driver control (`PhaseProtocolTests`, matrix M08) retains a
validator deadline, failed termination and unconfirmed reap while its late write
independently observes EPIPE. A fresh validator supplies only the next phase’s
record. The registered reader replay checks the encoded reply through Rust
assembly and the Python consumer and lifecycle oracle; fixture query answers
are controlled data, and the test independently cleans up the surviving child.

The validator driver starts its I/O deadline when the spawn returns. Cases that
need a record before that deadline spawn the `.validator` fixture through
`ValidatorStartGate`, which returns only after the fixture's start receipt names
the spawned PID, so a cold or delayed startup is not charged to the window:
the over-budget case and its delayed-start and never-executed-copy variants,
the partial-prediction override, the surviving validator, aggregate exhaustion
and M08. Their windows are 500 ms; aggregate exhaustion keeps a 500 ms total
binding under a 1,000 ms phase allowance and requires phase 0's own record.
The receipt is equipment, not evidence of a PolicyWitness deadline. The gate's
5-second watchdog and its spawn-to-receipt times use `CLOCK_UPTIME_RAW`, so a
system sleep can neither expire it nor stand in for a delay; a missing receipt
is an equipment failure reported before any behavioral assertion, and the gate
never reaps or signals a child. The delayed variant requires `delay_ms=1000` and
at least 1,000 ms to the receipt. The never-executed copy prints its
spawn-to-receipt time without asserting a bound. The
`validator_cleanup_unconfirmed_releases_worker` variants end at EOF and keep only
a 5,000 ms cap.

The live stale/future phase-release controls also check failure-detail units:
wait expiry reports its millisecond budget, while a rejected future release
reports the observed ordinal. Constructed unknown failure codes retain raw
detail without acquiring either interpretation.

## Host setup failures and descriptor collisions

`host_setup_controls` compiles disposable copies of the host sources with
selected native boundaries replaced by test adapters. It retains ordinary and
injected-failure runs, actual low-descriptor collisions, independent child
receipts and cleanup observations. Passing controls characterize both checked
refusals and paths that still spawn after setup failure; they do not certify
universal setup refusal. Rejected checker controls require the intervention,
child effect and cleanup evidence separately. The
[fixture contract](../../fixtures/host_setup/README.md) describes invalid-handle
containment and the limits of descriptor metadata. This case requires Swift and
clang and does not use the signed app; its sources, build log and receipts are
retained under `artifacts/controls/`.

## Host launch descriptor ownership

`launch_descriptor_controls` runs copied current host/validator drivers against
the selected signed worker. An independent observer challenges unused cells
through inherited writable mappings; host readback distinguishes the actual
evidence object from an identical writable decoy. Exact descriptor-number reuse
must survive driver teardown. Native spawn refusal and substituted earlier
setup failures retain one close and independent complete-range unmap observations.
High descriptors, self-duplication at fd 3 and separate fd 5 delivery preserve
worker entry endpoints, publications, release acknowledgement and confirmed reap.

Disposable source controls restore the old descriptor lifetime, retain a stale
deferred owner or omit the pre-spawn close-on-exec clear. The fixed candidate
assertions must reject each at its designated observation. Altered receipts
separately pin checker sensitivity. The [fixture contract](../../fixtures/launch_descriptor/README.md)
describes source transformations, object identity, cleanup and claim limits.
The case requires Swift, clang and a signed app; exact source copies, command
logs, receipts and rejected controls remain under `artifacts/controls/`.

## Actor interruption and handoff controls

The actor scheduler controls also retain a native application published during
cleanup after setup expiry, without making the expired setup usable. Controlled
host-clock advances distinguish excluded collection time from charged work
before release. A withheld native wait exposes lost ownership: later actors
remain unactivated and the recorded cleanup stays unresolved even after the
fixture independently reaps its child.

`actor_handoff_mutations` compiles disposable host sources. The baseline custody
copy must preserve the first issue's bytes while a later issue is published.
Aliasing the later outbound slot to the first must fail that exact observation.
C controls independently reject a shared answer cell and premature outbound
erasure. Four C variants of the inbound scan cursor must each fail a designated
`authority_binding` pass: a scan from slot 0 still visits and loads the single
slot after its acknowledgement, a prefix set past the last acknowledged slot
steps over an early hole, a prefix advanced over shared acknowledgement words
moves past a word this worker did not store, and a preparation that keeps the
previous prefix never services the next region's committed slot. Compilation errors or unrelated failures do not establish sensitivity.
A removed termination gate must fail an independent native reap observation
before dependent collection; the source remains alive after its final phase.
This opt-in control requires the built app, Swift and clang. Handoff controls
use synthetic authority; the gate control uses fresh signed workers and no
native extension calls. It retains
source edits, build receipts and assertion logs, with build products in scratch.

## Host setup oracle sensitivity (opt-in)

`host_setup_oracle_sensitivity` preserves and runs the unchanged setup recipe and
checker against a baseline and three disposable host variants: the readiness
pipe's read end replaces its write end, the worker's shared-memory argument names
the ready descriptor, or evidence cleanup unmaps only one page. Every legacy
receipt and checker result remains available. Supplemental copied-fixture
instrumentation records the child's actual argv and `F_GETFL` access modes,
and scans exact native `mach_vm_region` ranges before and after the owner's
unmap. Each query retains its native result, returned range and object-name
right deallocation. The complete acquisition supplies the positive control;
full unmapping must leave no overlap with that range. A surviving owned suffix
is re-confirmed across its complete extent and independently unmapped, with its
cleanup return and subsequent absence retained before fixture exit. The legacy
map counter is recorded before that fixture cleanup and is never repaired.

The case requires the baseline to agree with those independent observations and
the controlled counterexamples to survive the old oracle. A pass characterizes
oracle blind spots; it does not establish product safety or fix those checks.
Sources, exact substitutions, hashes, build logs, original receipts and separate
observations are retained under `artifacts/controls/`. The additional observer
calls and cleanup exist only in these copied fixtures; this case requires Swift
and clang and does not use the signed app.


## Confirmed-reap acknowledgement

`CWorkerLifecycleTests` holds an ABI fixture until the host's native polling
wait, after the last acknowledgement/done samples. Clean completion and fatal
SIGTERM without `done` must both recover the previously unseen acknowledgement
at confirmed reap, qualifying the collected query while preserving each run's
actual disposition. An injected ownership error before acknowledgement keeps
order unestablished even when later reap is confirmed. `PhaseProtocolTests`
also checks that a later phase's ownership error leaves earlier established
phase credit intact.

The opt-in `reaped_ack_mutation` case copies the host and this bounded group,
then removes only final reconciliation. Both clean and fatal controls must fail
specifically at missing ownership credit; the broken-ownership control must
still pass. It retains exact copied sources/hashes, build/run commands and logs,
fixed/mutated host source and structured results. It requires Swift and clang,
uses isolated build output and does not modify or use the inspected app.

## Exec reader mutations

The opt-in `exec_reader_mutations` case copies the Swift package and runs only
`ExecObservationTests`. The baseline must pass all three controls. One source
variant bypasses the actual completed-slot gate: the self-killed ABI fixture's
fully written exec metadata must trip the existing absence assertion. Another
variant supplies a fabricated ordinary exec account when metadata is missing;
the typed constructor receives an independently authored absent observation,
and the unchanged assertion rejects the invented `not_requested` record. The copied package retains the source
identity solely to reach these oracles; the inspected app is unchanged.

The controls retain copied sources and hashes, actual compiler/run commands,
logs and exact designated failures. The native fixture is compiled against the
same copied ABI identity and owns no exec descendants. These controls establish
host interpretation, not sandbox behavior or successful process cleanup.

Actor review controls check the kernel descriptor inventory of launched actors,
including a deliberately inheritable host descriptor; a real authority-name
collision before any launch; zero execution allowance before activation; and
an actual native issue interrupted before result publication. The retained
replies run through the Rust and independent Python readers with mutations
of nonnull results, resource statuses, handles and transfer acknowledgements.
Source acknowledgement controls distinguish completed matching publications
from withdrawal, timeout and duplicate request samples.

Actor collection controls run one applied and one declared-unapplied actor
through the scheduler with the shipped worker and supply the phase's validator
result at reply assembly: a clean collection, a failed spawn, a decode fault, a
read failure, a failed validator pipe, a failed query serialization and an
exhausted allowance. Both modes must select the same summary, and every
assembled reply must pass reporting admission. No validator runs in these rows.
