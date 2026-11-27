# Refresh the build after a declaration changes

The timing work gave the parser and the help card the same timeout declaration. Changing the verify default from 5,000 to 6,001 milliseconds in a disposable build moved the card, the client argument and the transport capture together. The ordinary run still used 240,000 milliseconds. The maintainer also had to regenerate the interface inventory before building. That last step is the part of a declaration change that the build workflow should make easier. [Timeout declaration](../controller/src/interface/run_args.rs) · [Recorded mutation](../controller/interface/mutations.json) · [Signed invocation check](../tests/suites/integration/timeout_cards.py)

## Prepare the existing workflow

For a change that reaches a generated file, a maintainer should be able to start at the stale-copy diagnostic, identify the authored input, refresh its consumers, and review the result before signing. The signed build already checks tracked copies without rewriting them. A refresh is an explicit maintainer action and its diff is available for review. [Build workflow](BUILD.md) · [Generator contracts](../tests/suites/source_drift/README.md#generator-contracts)

The following preparation can land with the existing tools:

- Use the documented timeout change to check the repair instructions from a stale inventory through a clean second generation. Reconcile the Makefile help and the generator documentation wherever they send a maintainer to the wrong command. The interface inventory refresh invokes Cargo explicitly. Its ordinary check reads the committed inventory. [Makefile](../Makefile) · [Interface commands](../controller/interface/README.md#commands)
- Record dependencies where following a check's suggested repair would leave another copy stale. For example, the limits generator refreshes authored scalar spans, the contract generator presents them in the technical documents, and the interface field export records a digest of its manifest input. Identify which changes require separate review of a shape or layout golden. Keep that account beside the existing generator instructions. [Contract generation](contract/README.md) · [Field exports](request_fields.py)

## Verify a maintainer refresh

When adding a refresh command for an authored change, list it in `make help`. Exercise it on a clean baseline and then on a disposable checkout with a deliberate edit. Capture the initial stale diagnostic, inspect the generated diff, and check that a second invocation produces no additional changes. Run the read-only build checks afterward. The dependency order is sound when the final check finds every affected consumer current, including ones refreshed transitively. [Generator verification](../tests/suites/source_drift/README.md#generator-contracts)

Compare the signed artifact with the behavior intended before the edit. For the timing example, read the card and the timeout used for the invocation. Record the tested artifact, inputs and observed values. A fresh inventory alone establishes only that the inventory describes its inputs. [Timing invocation checks](../tests/suites/integration/timeout_cards.py)

## Carry the result into maintenance

Put the verified command and its review steps in the build documentation. Put any dependency or stale-check correction beside the generator that owns it. Future declaration changes can use that procedure where it applies, with their own observed behavior as the acceptance check.
