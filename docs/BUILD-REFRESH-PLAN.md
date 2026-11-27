# Refresh the build after a declaration changes

The timing work gave the parser and the help card the same timeout declaration. Changing the verify default exposed a separate build step. The maintainer had to regenerate the interface inventory before the signed build would reflect the edit. The build workflow should make that repair easy to find and verify. [Timeout declaration](../controller/src/interface/run_args.rs) · [Recorded mutation](../controller/interface/mutations.json) · [Signed invocation check](../tests/suites/integration/timeout_cards.py)

## Repairs verified with the existing tools

For a change that reaches a generated file, a maintainer should be able to start at the stale-copy diagnostic, identify the authored input, refresh its consumers, and review the result before signing. The signed build already checks tracked copies without rewriting them. A refresh is an explicit maintainer action and its diff is available for review. [Build workflow](BUILD.md) · [Generator contracts](../tests/suites/source_drift/README.md#generator-contracts)

| Edit in a disposable checkout | What detected it and what restored agreement |
| --- | --- |
| Verify timeout default increased in the interface declaration | The interface check passed on the committed inventory. Cargo refused the stale copy during `make build`. The command in its diagnostic, `tests/lib/python.sh docs/generate_interface.py --refresh-inventory`, changed only the inventory. Repeating it produced an identical tracked diff. After rebuilding, the verify card, client argv and transport capture all reported the increased default. Ordinary run and direct-client captures retained their original default. |
| Inventory value for `extension_reference` changed from 63 to 64 in a documentation fixture | Refreshing the limit spans exposed a stale Rust field export. Refreshing the interface updated that export and the help inventory. Contract generation updated REQUEST and the public snapshot. Repeating the sequence preserved the diff. This fixture exercised documentation and export dependencies. |

`make help` now points to the repair procedure. The generator account gives the dependency order and identifies the review required for shape and layout goldens. The verification record identifies the signed artifacts and the measured observations used above. [Build repair procedure](BUILD.md#repair-a-stale-generated-copy) · [Generator contracts](../tests/suites/source_drift/README.md#generator-contracts) · [Verification record](../records/build-refresh/verification.json)

## Verify a maintainer refresh

When adding a refresh command for an authored change, list it in `make help`. Exercise it on a clean baseline and then on a disposable checkout with a deliberate edit. Capture the initial stale diagnostic, inspect the generated diff, and check that a second invocation produces no additional changes. Run the read-only build checks afterward. The dependency order is sound when the final check finds every affected consumer current, including ones refreshed transitively. [Generator verification](../tests/suites/source_drift/README.md#generator-contracts)

Compare the signed artifact with the behavior intended before the edit. For the timing example, read the card and the timeout used for the invocation. Record the tested artifact, inputs and observed values. A fresh inventory alone establishes only that the inventory describes its inputs. [Timing invocation checks](../tests/suites/integration/timeout_cards.py)

## Carry the result into maintenance

Put the verified command and its review steps in the build documentation. Put any dependency or stale-check correction beside the generator that owns it. Future declaration changes can use that procedure where it applies, with their own observed behavior as the acceptance check.
