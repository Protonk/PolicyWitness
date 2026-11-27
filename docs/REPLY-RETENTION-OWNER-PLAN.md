# Give the client's reply retention one owner

The client can correctly retain a prefix and the controller can still reject that capture if their byte limits disagree. Today Swift, Rust and the independent Python reader each declare the maximum. Give the number to the Swift client, then follow an actual retained prefix through both readers. The acceptance table specifies the production maximum to preserve and the larger maximum to exercise on a disposable build.

The maximum counts the binary host result bytes the client keeps in its capture. A longer reply is kept as a prefix of exactly the maximum, with distinct received and retained counts and `truncated` set, and the controller returns `runner_reply_truncated`. Base64 appears only in public JSON presentation and is not counted. The frame cap, the decoded-storage budget, the reservation control allowance and the controller's capture of client output have separate owners. Changing which bytes count, what a truncated reply admits or which evidence survives calls for its own contract review. [Transport inventory](LIMITS.md#queries-and-transport) · [Retained reply statement](contract/20-transport.surface.md)

## Where the retention count is set

The Swift and Rust value tests each compare a compiled constant with the manifest. The capture controls also pin the Python reader's numeral.

| Owner or consumer | Implementation work |
| --- | --- |
| Swift client | Author the maximum as `PWRunnerTransportLimits.runnerReplyBytes`, written as one integer literal in place of today's product. `PWRunnerReplyCapture` applies it when the client session captures a reply. This declaration is the owner. [Transport limits and capture](../runner/Sources/PWRunnerCore/PWRunnerTransport.swift) · [Client session](../runner/Clients/PWRunnerClient/PWRunnerClientSession.swift) |
| Rust controller | Project the maximum into the typed `REPLY_CAPTURE_BYTES` constant. Production capture admission checks counts, the marker and the length of the retained raw bytes. The test-only base64 decoder also uses the constant for its encoded and decoded bounds. Preserve those checks on their respective paths. [Capture reader](../controller/src/runner_client.rs) |
| Independent Python reader | Project the maximum into `REPLY_BYTES`. Its capture validation and host decoding remain independently written. Update the module's opening statement to identify the build-specific constant it consumes. The compiled Swift producer and the agreed sizes below provide the value and behavioral checks. [Python reader](../tests/lib/runner_client_capture.py) |
| Inventory and presentations | Project the `value` cell of `client_reply_retention` into the existing manifest shape. Its unit, counting rule, consequence and destination remain authored. The existing generators feed LIMITS, the transport surface's limit spans and retention arithmetic, and their presentations in RESPONSE and ARCHITECTURE. Keep `route` at `"none"` (—). The draft result-help wording in the limits review belongs to that review. [Manifest](limits.json) · [Proposed help entry](../records/limits-review/proposal.md) |

Expose the update as `make refresh` and list it in `make help`. Read the named integer literal from `PWRunnerTransportLimits.runnerReplyBytes`. Diagnose a missing or duplicate declaration, an expression or a value outside the supported byte-count range. Write the Rust and Python constants and the `value` of the `client_reply_retention` manifest row. [Makefile](../Makefile)

Carry the new cell through the transport and wire limit spans, contract shapes and stamps, and the interface export and inventory that consume the manifest. Include worker identity since its inputs cover Swift sources under `runner/Sources`. Use the existing generation tools, check all affected outputs, and make the stale-copy diagnostic identify `make refresh` before compilation or signing. [Transport statement](contract/20-transport.surface.md) · [Wire limits](contract/21-wire.surface.md) · [Interface refresh](../controller/interface/README.md#commands) · [Worker identity](generate_worker_identity.py)

The existing value tests compare the compiled Swift and Rust constants with the manifest cell. After projection they check that the copies agree. State that scope in the manifest's coverage note. The acceptance table below supplies the independently chosen byte counts. [Swift value test](../runner/Tests/PWRunnerCoreTests/ReservationAdmissionTests.swift) · [Coverage table](LIMITS.md#grounding-and-coverage)

## Follow the captured bytes through the readers

The transport statement records native outcomes between the retention maximum and the frame cap as unobserved. Use constructed captures to exercise these sizes and label them accordingly in the suite account. The ordinary signed run below checks XPC delivery at its own measured size. [Transport contract](contract/20-transport.surface.md)

The existing Swift test builds replies around the maximum. The Python truncation control flips a marker on a small reply. Test the readers on the producer's actual counts and retained bytes. Capture admission and host-frame decoding are separate decisions. For example, a buffer of repeated `0xff` bytes can be fully retained and still be malformed as a host frame. [Swift capture test](../runner/Tests/PWRunnerCoreTests/ReservationAdmissionTests.swift) · [Controller admission and decoding](../controller/src/runner_client.rs)

| Constructed reply | Evidence to check |
| --- | --- |
| Exactly at the maximum | Both readers admit the capture. Verify equal received and retained counts, `truncated` false and byte-for-byte retention of the input. A claim that the enclosed host result decodes also requires a valid typed host frame. Use the existing dense-reply control for that claim. |
| One byte over | Verify the retained bytes equal the input prefix, the received count is the measured length and `truncated` is true. Both readers accept the outer capture and withhold a host result. The controller reports `runner_reply_truncated`, exits 1 and preserves the prefix. |
| Retained count one above the maximum | Each reader rejects the capture. Keep this rejection separate from the marker and count-agreement rejections so combined faults stay visible. |

Use a distinguishable payload so a same-length suffix would fail the prefix check. Exercise the production Swift capture and binary encoder, Rust capture admission and the public base64 representation the Python reader accepts. Each boundary input is about 100 MB. Process fixtures serially and record the lengths, digests and dispositions in the suite output so a passing check needs no permanent large fixture. [Dense receipts and their reader](../tests/suites/runner_unit/porcelain_replies.py) · [Python reader controls](../tests/suites/blackbox_e2e/runner_client_capture_controls.py) · [Result selection](../controller/src/interface/result.rs)

## Update the capture and footprint fixtures

- **Producer boundary.** Replace the three fixed reply lengths and their fixed expectations with the compiled maximum less one, the maximum and the maximum plus one. State the expected counts and marker as relationships among those lengths. [Reservation and capture tests](../runner/Tests/PWRunnerCoreTests/ReservationAdmissionTests.swift)
- **Largest ordinary reply.** Two checks require the dense reply receipts to stay below the retention maximum. Keep the relationship and take the maximum from the compiled or projected constant. A resize that puts the maximum below a dense receipt should fail here. [Swift dense receipts](../runner/Tests/PWRunnerCoreTests/ReplyMaximumTests.swift) · [Python dense reader](../tests/suites/runner_unit/porcelain_replies.py)
- **Largest capture.** The maximal-capture test fills every bounded field beside a retained reply at the maximum and requires the encoded capture to fit its stated bound. Size the reply from the constant. Leave the bound and the neighboring limits' literals with their own owners. A resize that breaks the bound is a finding about that relationship, not a literal to repair. [Reservation and capture tests](../runner/Tests/PWRunnerCoreTests/ReservationAdmissionTests.swift)
- **Python reader's fixed statement.** The capture controls assert that `REPLY_BYTES` equals the production numeral. Replace that pin with the byte-count and marker checks above. Check the intended production size during acceptance. [Python reader controls](../tests/suites/blackbox_e2e/runner_client_capture_controls.py)
- **Response footprint.** Its source-ownership record, size check and constructed control each repeat the retention maximum. Take the expected host retention for those checks from the build's reader. Keep the rejection of a mismatched receipt, and keep frame size and measured footprint associated with their own sources. Run `witness_contract/response_footprint` and `witness_contract/response_footprint_controls` against the corresponding build. [Footprint checks](../tests/suites/witness_contract/check_response_footprint.py) · [Constructed controls](../tests/suites/witness_contract/response_footprint_controls.py)

## Acceptance at the production and resized maxima

These byte counts specify the intended capacities independently of the Swift declaration. Compare the recorded sizes and dispositions against them even when the projections are internally consistent.

| Signed build | Reply bytes retained whole, with equal received and retained counts | Reply bytes that must be marked truncated | Retained count and inventory maximum for the truncated reply |
| --- | ---: | ---: | ---: |
| Production refactor | 96,468,992 | 96,468,993 | 96,468,992 |
| Disposable resize | 100,000,000 | 100,000,001 | 100,000,000 |

Confirm that the dense receipts fit the disposable allowance and that the maximal capture fits the separate frame and stdout budgets. If a budget prevents the proposed resize, record the measured constraint. Agree a feasible trial size and its expected outcomes before rerunning acceptance.

1. Build and sign the refactor with the production maximum. Run the repository's limit-change verification and the black-box reader controls, including the producer boundary, both reader boundaries, the dense-receipt and largest-capture relationships and the drift controls. Record the tested artifact identity, exact cases and outcomes. [Limit verification](../tests/AGENTS.md#verify-a-limit-change) · [Signed build](BUILD.md)
2. In a disposable worktree change only the authored maximum to `100_000_000`. Before refreshing, demonstrate the stale check refuses the change without writing outputs. Run the refresh, inspect its diff, verify idempotence and produce a separately identified signed build. Any hand repair needed for this numeric edit is a finding. Fix the dependency in the refactor and repeat the trial from it.
3. For each row, record the constructed boundary outcomes at the producer and at both readers, and read the published maximum from the inventory row of the matching checkout. On each signed build submit one ordinary `run` and require the capture in `data.runner_client.transport.runner_reply` to carry equal received and retained counts with `truncated` false, admitted by the controller. This shows the build's client and reader agree on a live capture. It does not exercise the boundary. Record both app identities, commands, measured lengths and result fields before disposing of the worktree. Label disposable development captures accordingly. The implementation branch lands at **96,468,992**.
