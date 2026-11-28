# Audit the CLI timeout refresh and admit three exec allowances

A maintainer should be able to edit the declaration that governs a default, run `make refresh`, review its diff and build the changed behavior. This plan starts with an independent audit of the two CLI defaults. It then takes the three allowances from the C worker through the same exercise. Keep the production settings in the implementation commit. Make deliberate changes to their values in disposable worktrees.

## 1. Audit the two CLI defaults

Start at `35568d7b` and review the change from `6ba64cbd`. The signed comparisons exercised `1a997b58`, including the BYOXPC architecture generator. The following commit changed only the drift test so it can edit Rust literals with or without digit separators. The [verification record](../records/build-refresh/cli-timeouts.json) identifies signed artifacts and outcomes. Its run directories are local development output. A fresh checkout can reproduce each comparison from its one Rust edit. [Command declarations](../controller/src/interface/run_args.rs) · [Refresh procedure](BUILD.md#repair-a-stale-generated-copy) · [Signed reader](../tests/suites/integration/timeout_cards.py)

| Trial | Run, milliseconds | Verify, milliseconds | Extra copies to inspect |
| --- | ---: | ---: | --- |
| Production | 240000 | 5000 | A clean refresh leaves the tracked tree clean. |
| Run only | 241003 | 5000 | Direct Swift client fallback, worker identity and the two reservation surface goldens. |
| Verify only | 240000 | 6001 | Installation statement, controller and response documents, BYOXPC graph, SVG and architecture table. |

1. In two clean worktrees change one arm of `Timeout::default_ms` per table row. Run `tests/lib/python.sh docs/generate_limits.py --check` before refreshing. Require a refusal naming the stale copies and verify it left the original diff intact. Run `make refresh`, save `git diff --binary`, run it again and byte-compare the two diffs. Inspect the manifest, cards, corpus, field-export digest and the additional copies in the table. On the run trial the only reviewed shape scalar that may move is `reservation_limits.client_rpc_wait.value` in transport and installation. On the verify trial both goldens must stay byte-identical. Check that prior observations and explicit timeout examples retain their original values.
2. In a disposable copy of the run trial introduce an independent discrepancy in the same transport golden, such as the effect text beside the default. Capture the golden bytes, run `make refresh` and require a shape refusal. Compare both goldens with their pre-command bytes. Repeat the limits drift case with the same two values spelled without digit separators. Also try removing the verify arm or making it a continued expression. The limits check must fail before writing its inputs. Restore each control before the next comparison.
3. Commit each one-edit trial with its projections before building. Use `make build IDENTITY="$IDENTITY"` and a fresh `PW_TEST_OUT_DIR=tests/out/runs/<name> tests/run.sh --case integration/cli.integration`. Compare the signed cards, omitted client argv and transport values to the trial table, then compare the direct client to the run column. Check both explicit operands, run's zero refusal before invoking a client, and verify's zero clamp. The verify check calls a deliberately uninstalled service and can establish what timeout was passed. Read `artifacts/timeouts/observed.json` alongside the saved commands and envelopes. Record the actual artifact digests and case outcomes. Investigate any discrepancy before crediting the audit.

## 2. Admit the exec child deadline, attempt budget and reap grace

Use the production `pw_worker_timing.h` as the owner. The existing `worker_limits.c` includes the worker, compiles the real expressions and prints all three rows. Use that path, or a smaller compiled reader of the same header if the comparison shows the existing printer is too expensive for ordinary checks. Keep the public repair command `make refresh`. Preserve the build's read-only freshness check and record the cost of any new compiler requirement there. Compare the existing native printer and limits check against independently chosen trial values. [Timing declarations](../controller/tools/pw_probe_runner/pw_worker_timing.h) · [Native printer](../tests/suites/runner_abi_layout/worker_limits.c) · [Compiled comparison](../tests/suites/runner_abi_layout/limits.py)

| Inventory row | Declaration and scope | Observation that distinguishes a changed allowance |
| --- | --- | --- |
| `exec_child_wait` | `PW_EXEC_CHILD_DEADLINE_MS_DEFAULT` starts its child allowance after spawn. The explicit override has its own ceiling, `PW_EXEC_CHILD_DEADLINE_MS_MAX`. | With enough plan budget left, an omitted override selects the child deadline. Use a controlled observation between the old and new edges. An explicit shorter allowance still selects its own edge. Check the worker usage text and the override ceiling separately. |
| `exec_attempt_budget` | The default is `PW_WORKER_WINDOW_MS - PW_EXEC_ATTEMPT_BUDGET_MARGIN_MS`. Change the margin for this trial. The worker's exec cutoff and the host's sentinel window have different start points and exclusions. | Observe a child bounded by the plan remainder, then `ETIMEDOUT` and no child at the next spawn. The trailing non-exec read still succeeds. Exercise the native budget override at its moved ceiling and just above. Check the Swift sentinel-to-budget relationship and the margin described in the manifest. |
| `exec_reap_grace` | `PW_EXEC_REAP_GRACE_MS` governs the nonblocking reap window after collection. Reap has its own start and stop reason. | Use the controlled clock with pending or interrupted waits across the changed edge. Check `reap.stop_reason` and last wait, including the missing exit status at expiry. Pair it with an owned leader reaped within grace. A real child reaped immediately cannot distinguish two grace durations. |

Map the three rows and their consumers before writing the projection. In particular the manifest's attempt-budget behavior and the Swift contract test both spell out the publication margin. Decide how to present that relationship and continue checking it against the independently owned host window. A change to the C window alone can reveal a host disagreement that needs review. Inspect the harness README's account of the default child deadline and the replay's assumptions about how many children fit. Keep fixture inputs and old run receipts identifiable as such. Admission to refresh does not confer a new help or guide route. [Swift relationship check](../runner/Tests/PWRunnerCoreTests/LimitsContractTests.swift) · [Worker argument parsing](../controller/tools/pw_probe_runner/pw_probe_runner.c) · [Harness account](../tests/suites/runner_c_worker_harness/README.md#exec-attempt-budget)

Land the three rows with their production values. In separate rehearsals change just the child literal, just the margin, and just the grace. Pick the new values and distinguishing inputs before harvesting any output. Choose a positive child default within the explicit ceiling and a positive derived budget below the worker window. Check the corrected value, the two unaffected rows and the exact changed files for each rehearsal. Exercise a zero or impossible derived allowance and an unrelated shape or ABI change. Retain the diagnostic and identify which files, if any, were already written when a later generator refused. Repeat the refresh after a successful repair and check the diff for idempotence.

These trial inputs give distinct old and new outcomes on the current defaults. Times in the table are milliseconds. Feed the omitted production value into the controlled worker path and retain the sampled edge. A fixture that passes its own explicit allowance can exercise the branch on both builds while missing the changed default.

| One source edit | Distinguishing controlled input | Old and new observation |
| --- | --- | --- |
| Child default to 9000 | Leader exits and streams close at 9500 after spawn, with plan budget to spare | Old completes naturally. New reaches the child deadline first. |
| Margin to 7000, giving a budget of 113000 | Attempt a spawn at worker active time 114000 | Old admits the spawn. New refuses it before a child exists. |
| Reap grace to 1250 | The owned leader becomes waitable 1125 after reap begins | Old exhausts grace with status unavailable. New can collect the leader's status. |

For the production commit run the [limit-change selection](../tests/AGENTS.md#verify-a-limit-change) on a signed app. For each resized build exercise the compiled C and Swift agreement and the affected behavior. Start with these catalog cases. Supply a fresh output directory per run.

```sh
tests/run.sh --case runner_abi_layout/c_swift_layout_agreement \
  --case runner_unit/pwrunner_core_unit_executable \
  --case runner_c_worker_harness/exec_control_states \
  --case runner_c_worker_harness/exec_attempt_budget_remainder \
  --case runner_c_worker_harness/exec_attempt_budget_sequence
```

The native control can place a clock sample on either side of an edge. The two short-budget cases show the spawned prefix, refusal and trailing read. Use a signed request through `run` for the public evidence, preserving the envelope and checking `exec_observation.collection.deadline_kind`, reap, PID and the trailing read. The [timing replay](../records/limits-review/timing/replay.py) has a worked specimen at production values. Adjust its workload in the rehearsal when a new ratio calls for it. Label shortened, controlled and production evidence separately. A value comparison demonstrates propagation. An unchanged behavioral check cannot establish that the moved edge was exercised. [Native control](../tests/fixtures/worker_lifecycle/exec_control.c) · [Reap evidence](RESPONSE.md#contract-lifecycle-exec_reap-stop_reason)

## 3. Report on continued admission

After the audit and the three admissions, return a report to the maintainer. Give each candidate its owner, one-line trial edit, compiled and observed result, signed revision, case results and a replayable evidence location. Include initial failures and the final selections that covered the repairs.

For each problem encountered, say which edit exposed it, which command noticed it, what manual repair remained and what accepting the wrong result would have hidden. Consider derived relationships with other owners, incidental generator writes, changes to reviewed goldens, fixture assumptions, and refresh or build-check costs. Report measured costs and distinguish observed failures from concerns that still need a trial. Close with the conditions under which another limit would be cheap to admit, and the conditions that call for separate review. If the three trials reveal no further obstacle, say which cases earned that conclusion. Bring broader fixes and additional admissions back for the next decision.

## Review outcome

All three allowances were admitted at their production values. The signed baseline at `02d8e8ab` passed 97 of 97 cases. The first resized selections left the pytest family unrun. Running it with its equipment installed exposed the dependence of three retained call sequences on the production grace. The [admission and rehearsal record](../records/build-refresh/exec-timing.json) preserves those original outcomes.

The call-policy fixture now supplies the original grace. All 58 sequences still match at the resized production grace, and changing the loop's polling cadence still fails the golden. The short-budget fixture supplies both allowances that establish its remainder. The timing replay sizes its requests from the inspected build and checks the actual child, plan, pre-spawn refusal and file read. The [review observations](../records/build-refresh/exec-timing-review.json) identify the signed replays and the positive and negative controls. The trial worktrees and raw runs are disposable.
