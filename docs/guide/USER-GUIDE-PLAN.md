# Guide work after 0.3.8

Use the guide's worked cases for the next reader's pass. The extension case starts from `example extension` and moves the file grant between readers. Runner help should let a reader decide what to keep after removal. The release plan stages both in 0.3.9 and the `guide` command in the 0.4.0 transition. [Worked cases](README.md#worked-cases) · [Release staging](../../CLI-TRANSITION-PLAN.md)

## Timing in 0.3.9

The signed development build carries both defaults and the result-card reference. The [worksheet](../../records/limits-review/README.md#wall-clock-limits-for-039) records the dispositions and the scripted reader checks. Repeat the tag-specific checks below with the release asset.

1. **Audit the 29 timing limits.** Use the existing worksheet to trace client submission and reservation, host and worker waits, actor scheduling, validator collection, and exec and cleanup. For each ID, record the starting field and enclosing record (or observable setting or outcome), clock owner and units, start, exclusions, shared allowance, expiry, and the evidence of what could continue. Reconcile the manifest and contract with the clock read, the report and a distinguishing control. For `reservation_retry_delay`, exercise retries with more and less than the nominal delay remaining. Compare the interval the client requests with the inventory’s description of a minimum and with the elapsed time between attempts. [Per-clock worksheet](../../records/limits-review/README.md#wall-clock-limits-for-039) · [Client scheduling](../../runner/Clients/PWRunnerClient/PWRunnerClientSession.swift)
2. **Make the timeout cards follow execution.** Have parsing and help use declarations for `--timeout-ms <n>` and each command’s default. Show the ordinary default on `help run` and the verify default beside `verify` on `help runner`. Check the effective value at client invocation with the option omitted and supplied. Ordinary run refuses zero. Verify clamps zero to one millisecond. Check the direct Swift client’s fallback. In a disposable signed build, vary only the verify default and compare both cards and both invocations against the control. [Defaults and verification](../../CLI-TRANSITION-PLAN.md#039-runner-help-and-recovery)
3. **Write “Which wait ended?” around two caller questions.** Open with “How long did this run take?” even when the outcome is `finished`. Give a command that works on a saved envelope. For example, with the result in `result.json`, this prints the controller-observed client interval in milliseconds when both stamps are present.

   ```sh
   /usr/bin/jq '.data.runner_client | (.ended_at_unix_ms | numbers) - (.started_at_unix_ms | numbers)' result.json
   ```

   Name the endpoints a caller could report alongside the number. The controller samples Unix time immediately before launching and feeding the client, then after child-output collection and request-writer completion. A wall-clock adjustment can reverse those stamps. Missing stamps leave the interval unavailable. For the client session’s own interval, show where to find `started_continuous_ns` and `ended_continuous_ns` in `data.runner_client.transport` when available. Explain the configured timeout as an allowance. For whole-command duration, time the invocation externally through CLI return. Retire “How long does a run take?” from QUESTIONS when this answer lands. [Controller stamps](../RESPONSE.md#contract-transport-client-started_at_unix_ms) · [Client clock](../RESPONSE.md#contract-transport-capture-clock_available)

   Use “Can PolicyWitness run every profile that `libsandbox` accepts?” to decide which waits need teaching. For a profile the compiler accepts, what can PW’s timing change about execution, the evidence returned or the caller’s next action? For the retry decision, compare timeout before invocation with `invoked` and `unknown` submission. Reproduce the existing delayed create and inspect the file after CLI return. For attribution, start at a later phase’s `budget_exhausted`, find the released attempt and read its observation before drawing a conclusion about the sandbox. Several clocks can support one explanation. For each row that meets this test, record the passage or cross-reference that explains the consequence. For a clock that adds only implementation detail, record the reason for keeping its explanation in the inventory. [Profile limits question](../QUESTIONS.md#can-policywitness-run-every-profile-that-libsandbox-accepts) · [Retry case](../PolicyWitness.md#deciding-whether-to-repeat-a-run)

Put one guide reference on bare `help result`, discoverable from the existing `result` topic on base help. The v0.3.9 reference adds these two lines to the card.

```text
  PolicyWitness.md — Which wait ended?
  https://github.com/Protonk/PolicyWitness/blob/v0.3.9/docs/PolicyWitness.md#which-wait-ended
```

Select the published document and heading with a typed reference. Render the release filename, actual heading and tag-bound link from it. A reader with the downloaded guide can find the heading offline. Preserve the result card's existing tail behavior, including `help result junk` printing the same augmented card. Only `help run` accepts field keys in 0.3.9. [CLI staging](../../CLI-TRANSITION-PLAN.md#039-runner-help-and-recovery) · [Guide publication receipt](../publication.py)

**0.3.9 acceptance.** Replay the documented reads on saved results. Check the duration calculation on a finished run and its empty output when stamps are missing. Check each timing claim against the owning control and the enclosing record, including `poll_stop_reason`, `grace_end`, `deadline_kind` and `setup_timeout` where applicable. Explain `acquisition_stop: attempt_limit` alongside `submission.state: not_invoked`. Follow `teardown_wait` and the final service observation to removal recovery. Verify the scripted help route on the extracted app, open the tagged heading and compare the staged standalone guide bytes with the signed publication receipt. Reproduce the delayed-create file observation on that app. [Acquisition stop](../RESPONSE.md#contract-transport-capture-acquisition_stop) · [Removal recovery](../PolicyWitness.md#use-an-external-runner) · [Release verification](../SIGNING.md#release-procedure)

The 24 proposed guide destinations remain in the worksheet until the extracted release, tagged heading and staged bytes pass these checks. Keep the existing route cells in the tagged inventory. After the published heading and release bytes have been verified, record the receipt on main and add the verified guide routes through the limits generator, preserving the two timeout-card routes. The two timeout cards already have independent CLI checks. The 0.4.0 CLI transition then tests how a live agent discovers and uses this material on a Mac. [Live agent trials](../../CLI-TRANSITION-PLAN.md#live-agent-timing-trials)

## Deliver one authored guide

Keep [PolicyWitness.md](../PolicyWitness.md) as the Markdown people read on the web,
download with the release and retrieve from the app. Give each of the five main
verbs one level-two heading consisting of its literal name, such as `## run`.
Within it, keep headings like “Why couldn't my app open this file?” and give
the author room to choose the questions and their order. The introduction and
the release stamp table can stand outside the verb sections. Keep internal
links to setup that several cases share. Preserve used anchors when regrouping
the stories, or repair the links at their owners.

Bare `guide` writes the entire document byte for byte. `guide <verb>` writes
the bytes from the start of that verb's heading up to the next heading of
level two or higher, or the end of the document. This includes the selected
heading, its subheadings, examples and original spacing. Have the build
locate the five unique headings with the repository Markdown reader and
retain their byte ranges. Missing or duplicate sections refuse the build.
A heading inside a fenced specimen is content. Use the verb declarations
for topic selection. Give an unknown topic or an extra argument a usage
diagnostic, empty stdout and exit 2. List the five choices in `help guide`.

Package the checked guide as a resource before sealing the app. Use the same
source bytes for section ranges, the signed publication receipt and the
standalone staged file. Include the resource and range inputs in build and
release verification. Preserve the guide's existing generated scalar spans
and stamp table. All explanations, including the selected passages, come
directly from the author's document. [Publication binding](../publication.py) · [Build and release checks](../SIGNING.md#release-procedure)

On the extracted release app, compare bare stdout with the tagged document
and staged release asset, including the final newline. Verify the digest and
build contract against the signed receipt. Compare each topic, including
`guide guide`, with an independently delimited slice of those bytes. Check
the adjacent heading, end of the last section, a heading-like line inside a
fence, and invalid topics and tails. Exercise delivery away from the checkout
and sidecar with no usable runner, registry, specimen or network. Check that
a failed write or flush reports failure. Publication read-back checks the
downloadable asset.

## Review the teaching

Run the worked blocks in order with the staged release and independently
prepared fixtures. Use the case table to check the asserted relationships
and the existing workflow controls for the operations they actually exercise.
Then give a reader a *nearby* question without its answer. For example, after
the absent/present failed-open lesson, give them a result in which the query
and attempted open name different files. Can they identify the file the
worker tried, say what the prediction covers and choose a control before
attributing the failure? Record their conclusion or next action and what
justifies it. Revise the passage, the example or the interface where the
reader needed an observation or choice they could not obtain. [Case table](README.md#worked-cases) · [Guide review procedure](../AGENTS.md#editing-the-guides-worked-cases)

## Ways to make progress

- **Press on an instruction.** Pick a choice the caller has to make. Try simplifying the instruction against two cases the reader still needs to distinguish. For instance, can an author check a repair to the exact specimen before authorizing its file effects? [User responsibilities](../REQUIREMENTS.md) · [Admission investigation](../../runner/Sources/ADMISSION-CHECK-PLAN.md)
- **Read a saved run as its recipient.** Give a reader the symptom and one envelope. Before showing the fixture notes or a second run, ask which explanations the worker's observation resolves and which need another observation. For a proposed field, identify who could observe it, when, and how it would change the reader's decision. [Failed-open passage](../PolicyWitness.md#why-couldnt-my-app-open-this-file) · [Four file-open trials and fixture account](../../tests/atlas/COMPARE-PLAN.md#fixture-account)
- **Try the lesson with the shipped app.** Start from what the build prints, edit the field that carries the lesson, and compare the results with independently prepared fixtures. Give build-specific lookups to the executable where it can answer them. Update the case table and rerun the guide when changing a worked case. [Guide editing rules](../AGENTS.md#editing-the-guides-worked-cases)

## Paired inputs

These original specimens come from direct runs of development build 1634 (`e7937ecc`) with the built-in runner on macOS build 25G241. Their contracts and absolute scratch paths belong to those trials. To repeat a pair, review both requests against the selected build, set its contract in working copies and replace every occurrence of the scratch target, including policy literals. Keep the original inputs intact. [Request admission](../REQUEST.md)

- **Move the grant.** Both readers use the same policy and sample the same file before and after consumption. The unapplied issuer transfers to Alice in one input and Bob in the other. Prepare a file with known bytes and compare the recipient's fresh read with the other reader's. Transfer equality answers the separate question of delivery. Use the pair to choose the edits for the extension passage. [Alice receives](experiment-inputs/ab_Alice.json) · [Bob receives](experiment-inputs/ab_Bob.json)
- **Move the queries in time.** Start with a fresh absent name for each trial. Create, read, unlink, read, create and read the same name in one worker. Grouping all six actions into one plan or putting each in its own phase changes when a path query is possible. Read the query and the worker result separately after creation and after removal. This pair is available to challenge a simplification that changes what the caller can ask. [One plan](experiment-inputs/spec_single.json) · [Six phases](experiment-inputs/spec_phases.json)
