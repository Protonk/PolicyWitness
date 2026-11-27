# Give the client's reply retention one owner

Make a resize require one authored number, one explicit refresh and a boundary check at each reader. Implement the refactor at the current maximum, **96,468,992**. Use **100,000,000** in a disposable build to prove that a maintainer can change the retention without hunting down literals.

The maximum counts the binary host result bytes the client keeps in its capture. A longer reply is kept as a prefix of exactly the maximum, with distinct received and retained counts and `truncated` set, and the controller returns `runner_reply_truncated`. Base64 appears only in public JSON presentation and is not counted. The frame cap, the decoded-storage budget, the reservation control allowance and the controller's capture of client output have separate owners. Changing which bytes count, what a truncated reply admits or which evidence survives calls for its own contract review. [Transport inventory](LIMITS.md#queries-and-transport) · [Retained reply statement](contract/20-transport.surface.md)

## 1. Carry the client's maximum through the build

Three hand-kept copies hold the number today. Two value tests compare the Swift and Rust copies with the manifest, so the manifest is what currently keeps them equal.

| Owner or consumer | Implementation work |
| --- | --- |
| Swift client | Author the maximum as `PWRunnerTransportLimits.runnerReplyBytes`, written as one integer literal in place of today's product. `PWRunnerReplyCapture` applies it when the client session captures a reply. This declaration is the owner. [Transport limits and capture](../runner/Sources/PWRunnerCore/PWRunnerTransport.swift) · [Client session](../runner/Clients/PWRunnerClient/PWRunnerClientSession.swift) |
| Rust controller | Project the maximum into a typed constant in place of the `REPLY_CAPTURE_BYTES` literal. Keep its three uses: the encoded-length bound, the decoded-length bound and the retention arithmetic in capture admission. Keep the reader's independent checks for negative counts, the truncation marker and agreement between the retained count and the retained bytes. [Capture reader](../controller/src/runner_client.rs) |
| Independent Python reader | Project the maximum into `REPLY_BYTES`. The reader's admission rules remain its own, written without production encoders, parsers or classifiers. Its capacity becomes the build's value. Revise the module's opening statement to say so. No compiled-value golden exists for Swift transport limits, and this plan does not add one. [Python reader](../tests/lib/runner_client_capture.py) |
| Inventory and presentations | Project the `value` cell of `client_reply_retention` into the existing manifest shape. Its unit, counting rule, consequence and destination remain authored. The existing generators feed LIMITS, the transport surface's limit spans and retention arithmetic, and their presentations in RESPONSE and ARCHITECTURE. Keep `route` at `"none"` (—). The draft result-help wording in the limits review belongs to that review. [Manifest](limits.json) · [Proposed help entry](../records/limits-review/proposal.md) |

Provide `make refresh` as the maintainer entry point and add it to the help card that opens the Makefile. Its first step is a single-purpose projection. The owner reader selects the `runnerReplyBytes` declaration in `PWRunnerTransportLimits` by name and rejects a missing or duplicate declaration, an expression, and a value the Rust or Python constant cannot represent. The projection writes the Rust and Python constants above and the `value` of the manifest row identified by `client_reply_retention`. Reuse existing generator helpers. Build no machinery for projecting other limits. [Makefile](../Makefile)

After the projections are current, `make refresh` regenerates limit spans, interface exports and inventory, contract shapes and stamps, and worker identity in dependency order. Worker identity is included because its inputs cover every Swift source under `runner/Sources`. This part of the command serves any authored input those generators read. Register the owning inputs with the read-only build checks. A stale projection should fail before compilation or signing and name `make refresh`. A second refresh should produce no further diff. [Generator contracts](../tests/suites/source_drift/README.md#generator-contracts) · [Interface refresh](../controller/interface/README.md#commands) · [Worker identity](generate_worker_identity.py)

The two existing value tests compare a compiled constant with the manifest cell. After projection they establish that the projection is current, not that the number is the intended one. Reword the row's coverage note in the manifest to say that. The agreed counts in section 4 carry the independent statement. [Swift value test](../runner/Tests/PWRunnerCoreTests/ReservationAdmissionTests.swift) · [Coverage table](LIMITS.md#grounding-and-coverage)

## 2. Exercise the boundary at the producer and at both readers

No request or test seam makes a host return a reply this large. The transport statement records native outcomes between this maximum and the frame cap as unobserved. Every boundary check here is constructed. Label it that way in the suite accounts and do not present it as evidence of XPC delivery.

Only the Swift producer is exercised at the boundary today. The Rust reader has the value comparison alone. The Python reader's truncation control flips the marker on a small reply. A client built with one maximum and a reader holding another would reject every truncated capture as inconsistent, and nothing run today would show it.

| Constructed reply | Evidence to check |
| --- | --- |
| Exactly at the maximum | The production capture type retains every byte, with equal received and retained counts and `truncated` false. The Rust reader and the Python reader each admit a capture with those counts and that many retained bytes as a complete host reply. |
| One byte over | The production capture type retains exactly the maximum, reports the measured received count and sets `truncated`. Each reader admits the capture as a truncated reply. The controller's result selection gives `runner_reply_truncated` with exit 1 and keeps the prefix. |
| Retained count one above the maximum | Each reader rejects the capture. Keep this rejection separate from the marker and count-agreement rejections so combined faults stay visible. |

Prefer captures written by the production Swift encoder and read back by each reader, as the dense reply receipts already are. Each boundary input is about the size of the maximum, and the Python reader takes it as base64. Keep such inputs in scratch or in memory unless a retained artifact is needed to explain a failure, and record the choice in the suite account. [Dense receipts and their reader](../tests/suites/runner_unit/porcelain_replies.py) · [Python reader controls](../tests/suites/blackbox_e2e/runner_client_capture_controls.py) · [Result selection](../controller/src/interface/result.rs)

## 3. Replace fixed test inputs with the relationships they exercise

- **Producer boundary.** Replace the three fixed reply lengths and their fixed expectations with the compiled maximum less one, the maximum and the maximum plus one. State the expected counts and marker as relationships among those lengths. [Reservation and capture tests](../runner/Tests/PWRunnerCoreTests/ReservationAdmissionTests.swift)
- **Largest ordinary reply.** Two checks require the dense reply receipts to stay below the retention maximum. Keep the relationship and take the maximum from the compiled or projected constant. A resize that puts the maximum below a dense receipt should fail here. [Swift dense receipts](../runner/Tests/PWRunnerCoreTests/ReplyMaximumTests.swift) · [Python dense reader](../tests/suites/runner_unit/porcelain_replies.py)
- **Largest capture.** The maximal-capture test fills every bounded field beside a retained reply at the maximum and requires the encoded capture to fit its stated bound. Size the reply from the constant. Leave the bound and the neighboring limits' literals with their own owners. A resize that breaks the bound is a finding about that relationship, not a literal to repair. [Reservation and capture tests](../runner/Tests/PWRunnerCoreTests/ReservationAdmissionTests.swift)
- **Python reader's fixed statement.** The capture controls assert that `REPLY_BYTES` equals the production numeral. Remove that assertion. Its purpose passes to the agreed counts in section 4, and a hand edit here would otherwise be required at every resize. [Python reader controls](../tests/suites/blackbox_e2e/runner_client_capture_controls.py)

## 4. Prove the next resize takes one edit

Use the following agreed byte counts as the independent acceptance expectations for this pilot. A typo in the Swift declaration can propagate consistently to both readers, the manifest and every presentation. Check the recorded boundary outcomes against these rows so that such a typo fails acceptance. Keep these two build-specific expectations in the acceptance record.

| Signed build | Reply bytes retained whole, with equal received and retained counts | Reply bytes that must be marked truncated | Retained count and inventory maximum for the truncated reply |
| --- | ---: | ---: | ---: |
| Production refactor | 96,468,992 | 96,468,993 | 96,468,992 |
| Disposable resize | 100,000,000 | 100,000,001 | 100,000,000 |

The disposable value was chosen above the dense receipts and with room, by estimate, for the largest capture inside the frame cap. Confirm both relationships through the section 3 checks on the resized build. If one fails, choose another value between them and record why.

1. Build and sign the refactor with the production maximum. Run the repository's limit-change verification and the black-box reader controls, including the producer boundary, both reader boundaries, the dense-receipt and largest-capture relationships and the drift controls. Record the tested artifact identity, exact cases and outcomes. [Limit verification](../tests/AGENTS.md#verify-a-limit-change) · [Signed build](BUILD.md)
2. In a disposable worktree change only the authored maximum to `100_000_000`. Before refreshing, demonstrate the stale check refuses the change without writing outputs. Run the refresh, inspect its diff, verify idempotence and produce a separately identified signed build. Any hand repair needed for this numeric edit is a finding. Fix the dependency in the refactor and repeat the trial from it.
3. For each row, record the constructed boundary outcomes at the producer and at both readers, and read the published maximum from the inventory row of the matching checkout. On each signed build submit one ordinary `run` and require the capture in `data.runner_client.transport.runner_reply` to carry equal received and retained counts with `truncated` false, admitted by the controller. This shows the build's client and reader agree on a live capture. It does not exercise the boundary. Record both app identities, commands, measured lengths and result fields before disposing of the worktree. Label disposable development captures accordingly. The implementation branch lands at **96,468,992**.
4. Close the acceptance record with every file the refactor changed, each marked authored, projected or regenerated. List separately each remaining occurrence of the production numeral and the reason it stays.
