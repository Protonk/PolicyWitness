# Equipment diagnostics and evidence loss

This review answers two caller questions about equipment errors and then audits every limit in the manifest for what a caller can tell was lost. The equipment comparisons ran on the runner and controller sources at `125a634fca555f30df9b53770886486aa569e14e`. The signed-app observations used `dist/PolicyWitness.app` build 1739 (`v0.3.8-63-g968b5824`). `git diff --stat 968b5824 125a634f -- runner controller tests docs/limits.json` is empty, so that app was built from the same runner, controller and test sources. The audit read [limits.json](../../docs/limits.json) at `125a634f` (blob `262602f47c2834ef6ea7d66f85571d524e22764d`), which has 111 IDs. [Worksheet](decisions.tsv) · [Review README](README.md#equipment-diagnostics-decided-for-039)

## Plain answers

**Can I tell whether an equipment message is complete?** No, not from the saved fields. The host keeps the longest prefix of complete characters that fits in 1,024 UTF-8 bytes and records nothing about the cut. An exact 1,024-byte message and a longer message cut to the same text are byte-identical in the saved result. A message of 1,022 or 1,023 bytes can also be a prefix when the next character would have crossed the bound. Rely on `operation`, the record's `reason` or `status` and, for a native error, `domain` and `code`. A message-only error has no domain/code pair, so its text is the only specific explanation. The messages actually observed on the signed app were 47 and 280 bytes.

**Can I identify a native error from the equipment domain and code?** Yes when the original domain fit in 128 UTF-8 bytes, which covers every domain the shipped producers are known to emit. A retained domain at or within a few bytes of 128 can be a prefix. The host's OSStatus and POSIX diagnostics carry Foundation's constant domain names. Foundation file errors carry `NSCocoaErrorDomain` (observed). A longer domain is cut without a marker and keeps its code. Two different domains with the same 128-byte prefix and code then produce identical saved error records, and nothing tells you that the domain is incomplete. Transport errors differ here: `domain_truncated` reports the cut, though it cannot tell you which domain it was either. Foundation's synthesized message ("The operation couldn’t be completed. (… error 17.)") happened to carry the full domain in two cases here. That's incidental and still subject to the message bound.

## Decisions

| Limit | Classification | User destination | Rationale |
| --- | --- | --- | --- |
| `equipment_diagnostic_bytes` | **Inventory only.** An unmarked retention bound on supplementary diagnostic text, not a capacity the caller sets or can act on. | The `message` field statement in [RESPONSE](../../docs/RESPONSE.md#contract-equipment-error-message) states the prefix rule, the absence of a marker and the role of message-only text. The LIMITS row keeps the value, the host and controller checks and the coverage note. The agreed equipment lookups on `help result` can cite the field statement; none needs a separate entry. | The constructed pairs show that the saved fields cannot distinguish an exact fit from a shortened message. The refusal itself is already carried by `operation`, `reason`, `preparation_failure` and any domain/code pair. On shipped paths, messages are fixed host strings, Foundation localized descriptions or decoder descriptions of the sealed inventory (source inspection), so the bound is defensive. |
| `equipment_error_domain` | **Inventory only, as a rule for preserving diagnostic identity.** The bound decides whether the domain still names the code's namespace. | The `domain` field statement in [RESPONSE](../../docs/RESPONSE.md#contract-equipment-error-domain) states the prefix rule, the merging of domains that share a prefix and the constant domains of host-assigned diagnostics. The LIMITS row keeps the value and the checks. | Distinct domains sharing the retained prefix and code read identically, while transport marks the same cut with `domain_truncated`. The domains observed and found in source are short Foundation constants, so callers can identify the error on every known path. The statement tells them when they could not. |

**A separate proposal, not adopted here.** The equipment error record could carry `message_truncated` and `domain_truncated` as the transport error does.

- **Distinction:** the caller would know that text or a domain was cut, instead of inferring it from length.
- **Why it matters:** the domain names the namespace of `code`, so a cut domain can attach the code to the wrong namespace without any sign.
- **Commitment that changes:** a porcelain schema field pair, producer, host and controller readers, shape goldens and RESPONSE.

No known shipped path reaches either bound, so the evidence alone does not make the change urgent.

## What reaches the reader

### Paths

Both forms run through the production request decoder, `admitSpecimen`, `ActorEquipmentPreparation.bind`, `actorPreparationRefusal`, `validateForReporting`, `pwRunnerPorcelainReplyData` and the client capture writer. The controller side runs `parse_runner_client_output`, `admit_reply`, `complete_execution` and `render_envelope`. Every in-bound case passed host reporting validation and controller admission with no disposition issue. Each case produced `normalized_outcome: runner_failed`, exit 1 and `process_disposition: no_worker`. [Producer](../../runner/Sources/PWRunnerCore/ActorEquipment.swift) · [Host reply checks](../../runner/Sources/PWRunnerCore/PWRunnerEquipment.swift) · [Controller checks](../../controller/src/porcelain_actor.rs)

- **Message-only inventory error.** The inventory decoder refuses an unknown top-level key, and `ActorEquipmentSystem.error` keeps `String(describing:)` as the message: `unknownField([RequestKey(stringValue: "<key>", intValue: nil)])`, 58 bytes plus the key. The saved fields are `data.runner_result.equipment_inventory.status: refused`, `.reason: worker_identity_mismatch` and `.error.operation: inventory_decode`, with `.error.message` and no `domain` or `code`. `preparation_failure.reason` is `worker_identity_mismatch` and no binding row exists.
- **Native error.** The controlled static inspection of the packaged selected worker returns what production `inspectStatic` returns for a failed signing-information read: verification status 0, reason `entitlements_unreadable` and `ActorEquipmentSystem.error("signing_information", NSError)`. The saved fields are `data.runner_result.equipment_bindings[0]`, with `status: refused`, `reason: entitlements_unreadable` and `signature_osstatus: 0`. Its `.error` carries `operation`, `domain`, `code` and `message`, and the same error appears at `data.runner_result.equipment_entitlements[0].error` with `status: failed`. `preparation_failure.binding_ref` is 0.

### Constructed comparisons

Message text is identified by byte length and SHA-256 in [the observations](evidence-loss/equipment-observations.json).

| Cases | Input difference | Saved fields |
| --- | --- | --- |
| `message-only-decoder-exact`, `-longer` | Key of 966 bytes, giving a 1,024-byte description, versus a 2,048-byte key giving 2,106 bytes. | Both messages are 1,024 bytes and differ. The exact fit ends `", intValue: nil)])`; the shortened one ends inside the key. Only knowledge of the description format reveals the cut. |
| `message-only-decoder-multibyte` | Bytes 0–1,022 ASCII, then `é` at bytes 1,023–1,024. | Message is 1,023 bytes; `é` and everything after it are dropped. |
| `message-only-constructor-exact`, `-longer` | 1,024 ASCII bytes versus the same text plus a tail, both given to the production constructor at `inventory_decode` in place of the decoder's error. | Identical saved `equipment_inventory.error` records (message SHA-256 `789dfbfa…`). |
| `native-exact`, `native-longer` | NSError localized description of 1,024 ASCII bytes versus the same plus a tail; domain `PWEvidenceLossDomain`, code 4. | Identical saved binding errors (message SHA-256 `6ab72eeb…`). |
| `native-multibyte` | 1,023 ASCII bytes, then `é`. | Message is 1,023 bytes. |
| `native-combining` | 1,022 ASCII bytes, then `e` and U+0301. | Message is 1,022 bytes: the whole character is dropped. |
| `domain-alpha`, `domain-beta` | Domains of 134 and 133 bytes sharing a 128-byte prefix; code 17, operation and localized description fixed. | Identical saved records. Both domains read as the 128-byte prefix with code 17. |
| `domain-alpha-synthesized`, `-beta-synthesized` | The same domains without a localized description. | Domains identical; Foundation's synthesized messages (185 and 184 bytes) differ and contain each full domain. |
| `receiver-message-1025`, `receiver-inventory-message-1025` | A produced reply with one carried message replaced by 1,025 bytes (binding error, then inventory error). | The host's writer refuses the rich report and emits the evidence-preserving degraded one: `normalized_outcome: runner_reporting_failed`, `reporting_failure.diagnostic: equipment error message bound`, `evidence_retained: true`, exit 1. The saved record still carries the 1,025-byte message. The controller adds no finding because degraded replies skip actor validation. |
| `receiver-domain-129` | One carried domain replaced by 129 bytes. | The same, with diagnostic `equipment error domain bound` and the 129-byte domain retained. |
| the three receivers `-unvalidated` | The same replies encoded directly with `pwPorcelainEncode`, without host reporting validation. No production host emits these. | The controller admits the frame. `runner_sandbox_diagnostics.process_disposition: withheld`, `disposition_integrity: invalid` and one `actor_evidence` issue result: `equipment binding path, identity or error bound` for both binding cases and `equipment inventory path or error` for the inventory case. The outer outcome stays `runner_failed`, exit 1. The detail does not name the field. |

The transport rows use the same NSErrors in a submission-stage `xpc_error` capture written as `PWRunnerClientSession.connectionFailed` writes it, read at `data.runner_client.transport.error`.

| Cases | Saved transport fields |
| --- | --- |
| `transport-exact`, `transport-longer` | Both messages 1,024 bytes with the same SHA-256; `message_truncated` is `false` for the exact fit and `true` for the longer input. |
| `transport-multibyte` | 1,023 bytes, `message_truncated: true`. |
| `transport-combining` | 1,023 bytes ending in `e`, `message_truncated: true`. The client cuts at a Unicode scalar, so the accent is dropped and the visible text changes. |
| `transport-domain-alpha`, `-beta` | Identical records: the 128-byte prefix, code 17, `domain_truncated: true`. |

### Signed-app observations

Each request named one actor and replaced its selected worker with `_test_overrides.actor_equipment_executable_paths.selected`. Both packaged bindings were `bound` and no actor launched. Each run returned `runner_failed`, exit 1, `preparation_failure.binding_ref: 2` and no disposition issue. [Observations](evidence-loss/signed-observations.json)

| Override | `data.runner_result.equipment_bindings[2]` |
| --- | --- |
| A clang-built executable with mode `0111` and a 200-byte name | `reason: inspection_failed`; `error`: `operation: worker_hash`, `domain: NSCocoaErrorDomain`, `code: 513`, and a 280-byte message, “You don’t have permission to save the file “u…u” in the folder “signed3”.” Foundation's text says “save” for a read; `operation` names the failing boundary. |
| A missing path | `reason: missing`; `error`: `operation: worker_path`, `domain: NSPOSIXErrorDomain`, `code: 2`, with no `message` key. |
| An ad hoc signature whose identifier is 256 bytes, which `codesign -d` read back intact | `reason: entitlements_unreadable`, `signature_osstatus: 0`; `error`: `operation: signing_information`, message-only `observation_limit or invalid signature metadata` (47 bytes). The failed entitlement row for binding 2 carries the same error. The message does not say which field crossed which bound. |

### Source-only conclusions

- The message sources are fixed host strings (`inventory limit`, `observation_limit`, `observation_limit or invalid signature metadata`, `required signature metadata absent`, `read-back unavailable`), Foundation localized descriptions of NSErrors from file reads, hashing and property-list serialization, and Swift decoder descriptions at `inventory_decode`. The last can exceed 1,024 bytes only for a malformed inventory that the build sealed. A file-error description embeds the file and folder names, each at most 255 bytes, so it stays well under the bound.
- The domain sources are `NSOSStatusErrorDomain` and `NSPOSIXErrorDomain`, assigned by the host, and the domains of Foundation NSErrors, `NSCocoaErrorDomain` on the paths read. No inspected path produces a domain near 128 bytes.
- The degraded reply keeps the out-of-bound field because `validateForReporting` with `reporting_failure` set skips the actor evidence checks, and the controller's `admit_reply` does the same. The receiver cases observed this; the reason comes from source. A reader of `runner_reporting_failed` should not assume that the retained evidence satisfies its bounds.

### Reproduce

Run from the repository root. Each `WORK` must be an unused directory; frames, envelopes and build products stay there and are not durable.

```sh
tests/lib/python.sh records/limits-review/evidence-loss/replay.py 125a634f "$WORK/replay" observations.json
tests/lib/python.sh records/limits-review/evidence-loss/signed_equipment.py dist/PolicyWitness.app "$WORK/signed" signed.json
tests/lib/python.sh records/limits-review/evidence-loss/reconcile.py 125a634f
```

[replay.py](evidence-loss/replay.py) exports the revision with `git archive`. It runs [equipment-text.swift](evidence-loss/equipment-text.swift) as the test executable of a copy of `runner/Sources`, built with `-DPW_UNIT_TEST_CONTEXT`. It then appends [equipment_replay.rs](evidence-loss/equipment_replay.rs) to the exported `run_flow.rs` and runs that one ignored test with its own target directory. The committed extract records the harness digests and the Swift 6.4.2, cargo and rustc 1.99.0 and macOS 26.7.1 versions. [signed_equipment.py](evidence-loss/signed_equipment.py) builds the fixtures with clang and `codesign`, then runs `policy-witness run` with each request. Both scripts replace the work directory in their output with `<work>`.

## Evidence-loss inventory

Each row groups limits that share a producer, receiver and outcome. A **marked prefix** is shortened and flagged or counted where the caller reads it. **Unmarked shortening** is shortened with no flag. **Whole-field withholding** omits, nulls or replaces a field while the rest survives. **Whole-record rejection** refuses a record, frame or reply with a diagnostic. **Never measured** means the original size was not observed. [reconcile.py](evidence-loss/reconcile.py) checks every ID and value in the tables below against the manifest.

### Marked prefixes

| IDs | Value | Overflow | The caller detects loss by | What else survives | Support |
| --- | --- | --- | --- | --- | --- |
| `exec_stream` | 1,023 bytes | The host keeps whole UTF-8 scalars of each exec child stream; on overflow a marker occupies part of the allowance. | `truncated` and `bytes_received` above `bytes_retained` for that stream; the retained count excludes the marker. | The other stream and the leader status. | [Live stream controls](../../tests/suites/runner_use_c_worker/check_exec_stream.py) |
| `worker_diagnostic` | 4,095 bytes | Each worker keeps the first 4,095 bytes of its primary diagnostic. | `worker_evidence.diagnostic.status` reads `truncated`; `length` counts retained bytes. | Every other worker publication. | [Worker evidence controls](../../runner/Tests/PWRunnerCoreTests/WorkerEvidenceTests.swift) |
| `client_error_message`, `client_error_domain` | 1,024 UTF-8 bytes; 128 UTF-8 bytes | The client keeps a prefix ending on a complete Unicode scalar; a combining mark can be separated from its base. | `message_truncated` and `domain_truncated`, independently. A cut domain leaves the code's namespace unknown. | `stage`, `reason` and `code`. | This review's transport cases · [Client controls](../../runner/Tests/PWRunnerCoreTests/ReservationAdmissionTests.swift) |
| `controller_output`, `policy_helper_output` | 285,212,672 bytes; 8,388,608 bytes | The controller keeps a byte prefix of each client or helper stream. | `stdout_truncated` or `stderr_truncated` with received and retained counts. A truncated stdout is never parsed, so client submission is unknown or no helper result is available. | The other stream and the counts. | [Capture retention](../../controller/src/runner_client.rs) · [Helper capture](../../controller/src/utils.rs) |
| `client_reply_retention` | 96,468,992 bytes | The client keeps a prefix of the host reply. | Outcome `runner_reply_truncated`; received and retained counts in the capture. | The prefix and the client capture; no host result is admitted. | [Retention replay](../../tests/suites/runner_unit/reply_retention.py) |
| `validator_fault_context` | 256 bytes | After rejecting a validator frame, the host keeps its first 256 bytes. | `context_truncated`, with `frame_bytes` above `retained_bytes`. | Earlier accepted verdicts. | [Prefix controls](../../runner/Tests/PWRunnerCoreTests/LimitsContractTests.swift) |
| `helper_import_depth`, `helper_import_count` | 8 levels; 64 records | The helper replaces a branch at depth 8 with a diagnostic record, or stops the inventory at 64 records. | `import_inventory.truncated` and the depth-limit record. | Records before the stop; compilation resolves imports on its own. | [Walker controls](../../controller/src/sbpl_imports.rs) |

### Unmarked shortening

| IDs | Value | Overflow | The caller detects loss by | What else survives | Support |
| --- | --- | --- | --- | --- | --- |
| `equipment_diagnostic_bytes`, `equipment_error_domain` | 1,024 UTF-8 bytes; 128 UTF-8 bytes | The host keeps the longest prefix of complete Swift characters; a combining sequence that crosses the bound is dropped whole. | Nothing in the saved fields. A length at or near the bound fits either reading. | `operation`, `reason` or `status`, `code` and `preparation_failure`. | This review |
| `attempt_error` | 255 bytes | The worker formats error text with `snprintf` into its 256-byte slot buffer and cuts longer text at a byte. | Nothing. Source shows fixed formats with `strerror` text or numbers, and timing-fault descriptions written through a bounded text writer. | `outcome`, `rc`, `errno` and `result_source`. | [Worker formatting](../../controller/tools/pw_probe_runner/pw_probe_runner.c), source only |
| `observed_path` | 1,023 bytes | The worker copies `F_GETPATH` output into the slot, clamping at 1,023 bytes; a failed call leaves the field absent. | Absence is visible. The clamp is not, but the kernel returns at most 1,023 path bytes (source inspection). | The host's separate `path_diagnostics`. | [Path capture](../../controller/tools/pw_probe_runner/pw_probe_runner.c), source only |

### Whole-field withholding

| IDs | Value | Overflow | The caller detects loss by | What else survives | Support |
| --- | --- | --- | --- | --- | --- |
| `specimen_id`, `request_label`, `test_override_path`, `step_id`, `parameter_key`, `phase_id` | 255 UTF-8 bytes; 63 UTF-8 bytes; 1,023 UTF-8 bytes; 63 UTF-8 bytes; 127 UTF-8 bytes; 63 UTF-8 bytes | A capacity refusal replaces or drops each unsafe echoed value: `<admission_refused>` for the specimen ID, an omitted `run_kind`, `unknown` for a legacy `policy.format`, dropped override paths and withheld step IDs, parameter keys and phase IDs. | The marker or the missing field, beside `admission_failure` naming the field, index, actual size, maximum and unit. | The exact counts; the saved request holds every original. | [Echo rules](../../docs/RESPONSE.md#contract-refusals-admission-echo) · [Boundary cases](../../tests/suites/failure_boundaries/check.py) |
| `request_failure_path_components`, `request_failure_path_component` | 8 items; 63 UTF-8 bytes | A structured request refusal withholds the whole location instead of shortening it. | `request_failure.path` is `null`; an empty array names the root. | `request_failure.code`; a retained `admission_failure.parameter_key` can still name the parameter. | [Path controls](../../runner/Tests/PWRunnerCoreTests/LimitsContractTests.swift) · [Rust controls](../../controller/src/request_patch.rs) |
| `compiled_profile` | 1,048,576 bytes | An oversized compiled object is not captured and the receipt reads `unavailable`. | `reason: worker_capture_refused`, which also covers unsupported, empty, unreadable and malformed objects; the receipt reports no object size. | Policy application and its evidence. | [Receipt fields](../../docs/RESPONSE.md#contract-profile-receipt) · [Capture controls](../../tests/suites/runner_abi_layout/capture.c) |
| `equipment_signing_text`, `equipment_path`, `equipment_entitlement_bytes` | 255 UTF-8 bytes; 1,023 UTF-8 bytes; 65,536 UTF-8 bytes | Host readback that finds an overlong identifier, team, executable path or entitlement XML withholds the value and fails the inspection; inventory decoding refuses overlong inventory strings. No prefix is reported. Readers also refuse an overlong carried value. | A static `entitlements_unreadable` or live `signing_readback_failed` with the shared message `observation_limit or invalid signature metadata`, or `observation_limit` for XML. The message does not say which field. | `operation`, the binding reference and the other rows. A static failure refuses preparation; a live failure cancels activation. | This review's signed identifier case · [Readback](../../runner/Sources/PWRunnerCore/ActorEquipment.swift); the path and XML cases are source only |
| `extension_token_payload` | 16,383 bytes | A nonnull native token longer than the payload is not published to the host, like an empty one. The native return's length is never measured. | `native_nonnull: true` with `token_length: 0`, `issued_uncustodied` on the token and `custody_unavailable` on its transfers; empty and oversized returns read alike. | The issue's native status. | [Extension boundaries](../../tests/suites/witness_contract/check_extension_boundaries.py) |

### Whole-record rejection

| IDs | Value | Overflow | The caller detects loss by | What else survives | Support |
| --- | --- | --- | --- | --- | --- |
| `validator_reply_step_id`, `validator_reply_operation`, `validator_reply_filter_type`, `validator_reply_filter_value`, `validator_reply_outcome`, `validator_reply_error` | 63 UTF-8 bytes; 127 UTF-8 bytes; 63 UTF-8 bytes; 1,023 UTF-8 bytes; 63 UTF-8 bytes; 511 UTF-8 bytes | The host rejects the whole validator record; accepted values are never shortened. | `decode_fault` names the field and keeps bounded context. | Earlier accepted records in `records`. | [Validator controls](../../runner/Tests/PWRunnerCoreTests/ValidatorEvidenceTests.swift) |
| `validator_reply_frame`, `validator_records_per_query`, `validator_reply_bytes_per_query` | 8,192 bytes; 2 items; 16,384 bytes | The first overlong frame or excess record ends decoding with a fault. The first read crossing the byte cap closes collection, and its partial line is never decoded. | `decode_fault`; `stdout_collection_stop: byte_limit`, with `stdout_bytes_received` counting the whole crossing read. | Earlier accepted records. | [Validator controls](../../runner/Tests/PWRunnerCoreTests/ValidatorEvidenceTests.swift) |
| `validator_query_payload` | 65,534 bytes | The validator drains an overlong query line. Admitted specimens stay below the bound. | One `parse_error` record with a null step ID. | Later query lines. | [Query boundary](../../tests/suites/runner_abi_layout/limits.py) |
| `porcelain_frame_bytes`, `porcelain_decoded_storage_bytes`, `porcelain_nesting` | 134,217,728 bytes; 134,217,728 bytes; 32 levels | The controller's reader refuses the whole frame before typed interpretation. | A decoding diagnostic; a short header or wrong magic can give the same diagnostic as excess length. | The client capture. | [Reader controls](../../controller/src/porcelain.rs) |
| `reservation_control_bytes` | 65,536 bytes | The client refuses an oversized reservation request or control reply before decoding. | `control_too_large` with `bytes_received` and `sha256`; `error.stage` and `submission.state` place it. | Earlier attempts in the capture. | [Client controls](../../runner/Tests/PWRunnerClientSessionTests/main.swift) |
| `equipment_metadata_bytes`, `authority_cleanup_name` | 32,768 bytes; 31 UTF-8 bytes | Reader checks refuse a carried record over the bound; the host builds its records within it. | `equipment binding metadata bound` or `equipment execution metadata bound` at host reporting; `authority_cleanup_reference` for the name. | The rest of the reply. | [Reader predicates](../../runner/Tests/PWRunnerCoreTests/LimitsContractTests.swift) |
| `authority_setup_cells` | 16 items | Each slot publishes once; an invalid published cell is omitted. | An integrity error for the omitted cell; an unpublished slot supplies no native result. | Valid cells, independently of the setup decision. | [Setup decoder](../../runner/Sources/PWRunnerCore/AuthoritySetupRuntime.swift) |
| `equipment_static_bindings`, `equipment_live_inspections`, `equipment_entitlement_records` | 4 items; 8 items; 12 items | Roles, overrides and admitted actors fix these populations. The controller refuses a reply whose binding or entitlement table exceeds its capacity; actor admission bounds the live inspections. | A `reply_capacity` finding, `equipment tables exceed native semantic capacity`, that withholds the execution disposition. | The retained reply. | [Reply geometry](../../controller/src/porcelain_admission.rs) |

### Never measured

| IDs | Value | Overflow | The caller detects loss by | What else survives | Support |
| --- | --- | --- | --- | --- | --- |
| `fresh_read_bytes`, `sysctl_read_bytes` | 64 bytes; 4,096 bytes | One bounded native read. `content_hex` spells at most 64 returned bytes; a sysctl read discards the value and returned length. | Nothing: neither the file size nor the value size is observed. A 64-byte `content_hex` can be a prefix, and `sysctl_failed` cannot establish the required size. | Descriptor identity, `rc` and `errno`. | [Read controls](../../tests/suites/witness_contract/check_extensions.py) · [Sysctl controls](../../tests/suites/runner_c_worker_harness/check_sysctl.py) |
| `equipment_inventory_bytes` | 1,048,576 bytes | The host reads at most one byte past the bound and refuses the file before decoding. | `reason: inspection_failed` with message `inventory limit` at `inventory_read`; the file's actual size is unknown. | The inventory path; no binding or launch follows. | [Boundary control](../../runner/Tests/PWRunnerCoreTests/ActorEquipmentTests.swift) |

### Remaining IDs by reason

| Reason | IDs |
| --- | --- |
| Specimen admission refuses the request before any worker starts. The refusal reports field, location, actual size, maximum and unit, and the caller's saved request holds the value. | `policy_source`, `probe_steps`, `policy_parameters`, `attempt_target`, `exec_arguments`, `exec_argument`, `parameter_value`, `query_operation`, `query_filter_value`, `probe_plan_label`, `phase_count`, `extension_reference`, `actors`, `actor_phases`, `actor_issues`, `actor_deliveries`, `actor_handles`, `actor_releases`, `actor_id`, `extension_issue_target`, `actor_required_entitlements`, `actor_entitlement_key` |
| The diagnostic helper refuses an oversized input as `policy_too_large` before walking imports or compiling. | `helper_source` |
| A wait, attempt count or scheduling interval. The [timing tables](README.md#wall-clock-limits-for-039) record what survives each. | `client_rpc_wait`, `runner_verify_wait`, `reservation_lease`, `reservation_rpc_wait`, `reservation_retry_delay`, `reservation_attempts`, `byoxpc_throttle_interval`, `host_exit_delay`, `worker_policy_transfer`, `worker_ready_wait`, `worker_sentinel_wait`, `worker_timeout_override_floor`, `worker_proceed_wait`, `worker_exit_grace`, `worker_fixture_delay`, `actor_setup_allowance`, `actor_execution_allowance`, `actor_release_wait`, `actor_lifetime_cutoff`, `actor_termination_wait`, `actor_exchange_allowance`, `phase_collection_wait`, `actor_collection_allowance`, `validator_collection_override_floor`, `validator_io_wait`, `validator_io_override_floor`, `validator_exit_grace`, `validator_release_margin`, `exec_attempt_budget`, `exec_child_wait`, `exec_reap_grace`, `runner_remove_teardown_wait`, `runner_remove_poll_interval` |
| Storage that PolicyWitness allocates from admitted counts. No reply value is shortened. | `phase_records`, `phase_publications`, `authority_slot_bytes`, `authority_setup_trailer`, `extension_token_storage` |

### Reconciliation and open cases

`reconcile.py 125a634f` found 111 distinct IDs in these tables and 111 in the manifest. No ID was missing, duplicated or extra, and every stated value and unit matched. Fifty IDs fall in the five loss kinds and 61 in the remaining reasons.

These questions remain open:

- `attempt_error` and `observed_path` rest on source inspection. No test drives a worker error past 255 bytes or a descriptor path near 1,023.
- For `equipment_signing_text`, `equipment_path` and `equipment_entitlement_bytes`, only the 256-byte identifier was observed on the signed app. Team IDs, executable paths and entitlement XML near their bounds belong to the signing follow-up.
- The porcelain rows give the manifest's reader behavior and the run flow's retention of the client capture. This review did not drive a frame over either 128 MiB budget.
- `compiled_profile` and `helper_source` report no original size that this review found. Whether the helper's `policy_too_large` result carries the size was not checked.
- The controller's finding for an overlong carried equipment message or domain does not say which field. This review observed that only for frames that bypassed host validation.
