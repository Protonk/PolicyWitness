# Give two limits one owner each, then decide what they share

Two limits each get one authored number, one refresh command and a boundary check. Each has its own plan and its own implementation. The merge then shows what the two results share, and that comparison decides whether limit projection becomes shared machinery.

| | Plan A | Plan B |
| --- | --- | --- |
| Limit | `policy_source` | `client_reply_retention` |
| Plan | [Policy-source owner plan](POLICY-SOURCE-OWNER-PLAN.md) | [Reply-retention owner plan](REPLY-RETENTION-OWNER-PLAN.md) |
| Authored in | C worker ABI header | Swift transport limits |
| Projected to | Swift host and client, Rust receipt reader, manifest cell | Rust capture reader, Python capture reader, manifest cell |
| Tests take the build's value from | Reviewed ABI golden, harvested from compiled C | Projected Python constant and compiled Swift constant |
| Consequence at the boundary | Refusal, followed through help to the inventory row | Truncation, checked at the producer and both readers |
| Boundary evidence | Signed live run | Constructed captures; no route produces a reply that large |
| Production value | 262,143 | 96,468,992 |
| Disposable resize | 2,000,000 | 100,000,000 |

## Why these two

The second limit has a different owner so the comparison cannot reduce to selecting one more definition from the ABI header. Of the 111 manifest rows, 23 name a header among their sources and 68 name only Swift. Like `policy_source`, `client_reply_retention` keeps hand copies in several languages and has an independent reader on the test side. It differs in owner language, in consequence and in having no terminator byte. [Manifest](limits.json)

A second limit from the ABI header, such as `probe_steps`, was set aside. Both implementations would edit the same header, Swift layout and ABI golden, and the shared part would be the header reader plan A already has.

## What both plans hold in common

- **One command name.** Each plan provides `make refresh`. Its first step is that plan's single-purpose projection. The remainder regenerates the existing generators' outputs in dependency order and belongs to no particular limit.
- **No projection factory.** Each projection selects one declaration by name and writes its named constants and one manifest cell.
- **Agreed counts.** Each plan states its production and disposable byte counts by hand in its acceptance table. A refreshed projection cannot supply that statement.
- **Unchanged routes.** Both manifest rows keep `route` at `"none"`.
- **Production values.** Each branch lands at its production value. The resized builds are disposable.

## Run the two implementations

Start each implementation in its own worktree from the same commit. Builds and test executions in one checkout share the checkout lock. Give each executor its own plan and not this page or the other plan, so that neither works from the other's design. Each plan closes with a list of changed files marked authored, projected or regenerated, and of the production numerals that remain. [Test execution and worktrees](../tests/AGENTS.md#preserve-and-clean-up-output)

## Decide the merge

Compare the two closing lists first. Combine the authored changes from both branches, then regenerate once. Both branches change Swift sources under `runner/Sources`, so each regenerates worker identity, contract stamps and the limits tables. Do not merge generated outputs by hand. [Generator contracts](../tests/suites/source_drift/README.md#generator-contracts)

| Question | What settles it |
| --- | --- |
| Which `make refresh` survives? | Both branches define it. Compare the generator order each derived and the stale checks each registered. Keep one chain with both projections ahead of it. A difference in order is a finding about a dependency one branch missed. |
| Do the projections share code? | Compare the two owner readers and writers. If the common part is writing one manifest `value` by row ID, keep two small generators. Introduce shared machinery only for parts that are the same in both and would be needed by a third limit. |
| Does the manifest still describe values, or receive them? | The manifest is a reviewed description that production code does not load. Each projected cell turns that row's value comparison into a check that the projection is current. Decide whether these two rows remain exceptions, with their coverage notes saying so, or whether projected values become the rule for limits with copies in more than one language. |
| Where should test readers get a build's value? | Plan A sizes fixtures from a compiled-value golden. Plan B projects into the Python reader because no such golden exists for Swift constants. Decide whether a second golden is warranted or whether projection into test readers is acceptable in general. |
| Did either resize need a hand repair? | Each plan treats one as a finding and fixes it before acceptance. A repair found in one branch may apply to the other. |

Accept the merged `make refresh` when a second run produces no diff and the drift suite passes on the merged tree. Record the decisions from the table where the surviving generator and its checks are described, then retire the three plans.
