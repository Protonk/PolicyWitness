# source_drift

Cross-checks the native source lists `meson.build` declares against the
tree. The test-only SwiftPM package (`runner/Package.swift`) follows
convention and auto-discovers the host's files (no `sources:` arrays to
drift), so the SwiftPM source set equals on-disk by construction; the
comparison that can actually ship a broken binary is meson.build vs the
tree. A file added under `Sources/PWRunnerCore/` but not wired into
meson.build (or vice versa) never reaches the production binary, and a
target pointed at a substitute file compiles that substitute, with no other
signal. The shared reader in `tests/lib/native_sources.py` reads the manifest
with `meson introspect meson.build --targets`, which needs no build directory
and lists every declaration regardless of the `xpc` option, refuses a target
name declared more than once (a dead declaration could otherwise stand in for
the live one), and pins every target: the host's core files plus the service
entry point, the shim's C files, the client's explicit shared contract sources,
session and entry point, and each native helper's known entry source. The client list
is declared independently of Meson; controls reject a missing shared source
and host-only processing added to the client. `build.sh` applies the same expectation to the configured
build directory after compiling, which reads what Meson actually evaluated.
Both check membership only; what the compiler does to those files is the
manifest's business, reviewed through its identity and the receipts. Failed
introspection is a script error, never a pass.

## Invariants

- The tree and meson.build's targets must agree on every compiled file set,
  compared as repository-relative paths: the `PWRunner` target carries the
  core files plus the service entry point, `PWCWorkerShim` the shim's C
  files, `pw-runner-client` the shared contract sources, session and entry point,
  and the selected/unentitled `pw-probe-runner` targets and `sb_api_validator`
  their known entry sources. A missing, duplicated or unexpected target is
  named.
- Discovery is recursive under the target dirs
  (`Sources/PWRunnerCore`, `Sources/PWCWorkerShim`), so moving a file
  within a target is
  invisible here; only adding/removing a compiled file trips the diff.
- `runner/Tests/`, `runner/Clients/`, `runner/Services/`, and
  `runner/augments/` are managed separately and are not part of the
  source-set check.

The shared prediction-unavailable operation/filter set in `ProbeRunner.swift`
must agree with the user guide. `planValidatorQueries` uses that set;
independent runner unit tests pin its exclusion behavior.
The checker also requires `planValidatorQueries` to branch on the shared set's
`contains` call and rejects host-local pair collections, literal operation/filter
entries and shadowing of the shared symbol. Function lookup reads
`CWorkerRequestPlanning.swift`; the local-table scan covers it and the
orchestrator, step-result, comparison and disposition owners. All five are
declared rule inputs, and a rejection control places a table in a second owner.
Controls also remove the planner and request-override definitions from their
owners and leave a malformed string in an extracted host owner. Comments,
string examples and uses outside the planner cannot satisfy the membership
check. This is a mechanical source convention, not a Swift semantic analysis;
a deliberate refactor of the condition requires reviewing the guard alongside
the runtime unit tests.

The host-source check covers Swift and C sources and headers under
`runner/Sources/`. It rejects direct calls/declarations and string-named
bindings to `sandbox_check`, `sandbox_apply`, `sandbox_compile_string`,
`sandbox_create_params`, `sandbox_set_param`, `sandbox_free_params`,
`sandbox_free_profile`, `sandbox_free_error`, `sandbox_extension_issue_file`,
`sandbox_extension_consume` and `sandbox_extension_release`. It also rejects `dlsym` of
those symbols and `dlopen` of literal libsandbox paths, including simple named
constants. Schema properties, comments, explanatory strings, unrelated dynamic
loads and C calling conventions are accepted. Controls exercise both groups
using an independently authored list of required APIs. Each required symbol is
removed from the rule's set in turn: its native-use examples must lose their
rejections, unrelated cases must retain their results, and restoration must
restore the complete baseline. File mutations also place each extension API
in the Swift host and C shim to exercise source-scope discovery.
Computed library/symbol names and complete Swift/C analysis are outside this
check. The companion [artifact check](../preflight/README.md) inspects the
shipped host's undefined symbols; the production C worker and validator retain
their sandbox API calls outside this source scope. Both checks look at symbols
and literal lookup forms rather than file paths because libsandbox is resident
in the dyld shared cache on a current macOS install: none of
`/usr/lib/libsandbox.dylib`, `/usr/lib/libsandbox.1.dylib` or
`/usr/lib/system/libsystem_sandbox.dylib` exists as a file, and the worker and
validator bind the library through the linker, so a path's presence or absence
says nothing about whether a process uses it.

The registry checks also compare catalog suite names with the suite directories
(every directory under `tests/suites/`) and the coverage table, require every
suite directory to have a README and every `run.sh` under one to be a case
command the catalog names, and require Baseline suites to have default catalog
cases. Planner controls add a suite script no case names, a suite directory
without a README and one the catalog lacks, and each is named; a Baseline
suite whose only case is nondefault is named, and the same suite with a
default case passes.

Two rules keep the one test interface the only one. No repository document may
show a case script as a command (`bash tests/suites/...`, `./tests/suites/...`,
a fenced script line, or a sentence telling the reader to run a script path; a
bare path in a code span is a location) or name the retired direct output
directory under `tests/out/runs/`; and the Makefile, `tests/accept-release.sh` and the
release helpers may name no `--suite`, `--case` or `--all` and may invoke
`tests/run.sh` only without arguments or with `--prune`. Planner controls add
each form to a document copy, a selector and an argument to the Makefile copy
and a selector to the acceptance copy, and require each to be named while a
location span and a comment pass.
Document discovery for the command rule is an explicit-root, pruned walk
through [repository_tree.py](../../../docs/repository_tree.py). The
command-document scope excludes `records/`, `dist/archive/`, `dist/evidence/`,
`tests/out/`, `.tmp/`, `builddir` (a prefix, so `builddir-old/` as well),
`controller/target/`, `tests/lib/vendor/` and `runner/.build/`, plus every
hidden path component, and removes those directories before descending; the
test-shell scope that `direct_python_start` uses covers `tests/**/*.sh` and
prunes only `tests/out/`. Neither scope follows a directory symlink. A matching
file symlink, a broken symlink or a directory named with the suffix remains a
candidate, so its read failure is reported rather than omitted. The prose and
link scope stays with `scanned_documents` in [generators.py](generators.py),
and generator-owned documents come from each generator's own declarations.
Inventory controls in both cases select an independently specified fixture
that includes nested and untracked files, prefix near misses, a root and a
nested `builddir`, hidden paths, the scope differences, each symlink kind, an
unreadable selected input and large excluded subtrees; an independent
instrument on directory enumeration shows that the excluded subtrees are never
entered and that the tree's own account agrees with it.
They also lock the two test-seam tables in `runner/README.md` to
`PWRunnerTestOverrides`, since those tables are the only documented key lists:
every stored property has a row, the request-block table holds the properties
outside `experimentalControls` and the controls table holds that list.
Property/table agreement does not verify request admission or decoding;
integrated cases exercise those boundaries.
Public-command controls separately verify selection and actual execution.

Dedicated rule controls remove a normalized-matrix row for an existing
`runner_outcome_*` suite, add a normalized-matrix row naming no constant, remove
and add attempt-matrix rows, add an attempt kind on either side, rename a Swift
case for a shared value, leave a numeric gap in the C enum, malform the C enum
(a precondition failure, status 2), add a test-seam row naming no property, move
an experimental control's row among the request block members, drop a control
from the Swift list so its row stands among the controls unsupported, add
a document-only prediction-unavailable pair and add an unknown landing path;
each is named, and every restoration passes.

Every rule is a row of the checker's `RULES` table: a stable ID, the function
and its declared inputs (required and optional files, directory membership,
patterns and named inventory scopes) plus the helper modules a fixture must
carry. Inputs may also be a function from a root to a declaration tuple: the
build rules use this to discover the current manifest's cited files at fixture
expansion time. Their inventory declaration includes the application and service
plists. A fixture built from the build table alone must pass every row; a new
citation must enter that fixture's input set.
A rule reads the tree it is given and returns records carrying its rule
ID, a stable diagnostic key, the path and line when known, a severity and the
message. The shared dispatcher in [drift_rules.py](../../lib/drift_rules.py)
runs each selected row once, in table order; no row depends on another's
result. A missing file or section, an enum or struct the parser cannot locate,
invalid JSON or a Meson introspection failure is a precondition record for that
rule alone: every other rule still runs, several rules reading the same bad
input each report it, and the status is chosen after all rules ran, 2 when any
rule was blocked by its input, 1 for drift (including a document the reader
refuses), otherwise 0. The summary names every rule in exactly one category,
`evaluated` or `input_blocked`, without reparsing inputs. `--root` points the
checker at a fixture, `--rule` selects rows and `--json` writes the records.
Planner controls remove the suite-coverage heading and add a host binding in
one scenario and require exactly `index_vs_disk` and
`baseline_in_catalog_defaults` blocked, each with its own record, the other 19
rules evaluated with the host diagnostic reported, and status 2. Every
scenario's reported rule set must equal the statically declared table, and a
dispatcher mutated to skip a registered rule passes an unexamined host binding
and is caught by that execution evidence. In-process controls call one rule
over two roots that share a relative path, in either order, over a same-size
rewrite with its mtime restored, and over a deleted then recreated input. The
host-invariance accepted and rejected snippets run once per case in the
planner; they test the rule and are not a production rule.

Two rules read the handwritten text of `docs/ARCHITECTURE.md`: every
top-level paragraph opening with "Known gap" is indexed, in order, by the
bullets of the document's last section, which lists nothing else; every row of
the evidence-channels table names its landing paths as code, and each is a key
of the reply or envelope shape golden. A third reads `docs/RESPONSE.md`: the
JSON fence under "Read the published example" must equal, as a JSON value, the
second action of the `initial-reads` phase in
[`EXAMPLE_DOCUMENT`](../../../controller/src/example_document.rs) without its
`step_id`. Planner controls refuse a fence naming another target and accept the
same value written compactly.
The `generator_contract` case holds the document graph's drift node to the
rules this script runs, and the form table below to the shared module's rules.

The Known gap rule covers ARCHITECTURE.md, BUILD.md, WORKER.md and CONTROLLER.md. Disposable
checkout controls add an unindexed gap, add its matching index entry, remove
the final heading and add a spurious index entry in each tour. Repaired and
restored copies pass; each rejected mutation names its document. Structure
controls hide a suite-coverage row, an outcome-matrix row, a test-seam row, a
prediction-unavailable bullet, the CLI command block, a Known gap paragraph, the
evidence-channels table in comments, and each is reported; so
are an evidence row without a landing column and a numbered index entry.

### CLI command block

`check_cli_surface_agreement` compares the first text block under the
controller README's "CLI surface (contract)" heading with the command
spellings of the [interface inventory](../../../controller/interface/README.md),
line for line and in order. A command added, removed, renamed or reordered on
one side only is reported.

### Interface literals

`check_interface_literals` reads the committed inventory for the functions
that consume each interface table, adds the two help functions, and scans
those blocks in [interface_literals.py](interface_literals.py). Inside them a
string or character literal may not be compared with `==` or `!=`, used as a
match or `matches!` pattern, or passed to a searching method such as
`starts_with` or `contains`: a spelling a governed path recognizes is a
definition under `controller/src/interface/`. The card renderer may hold no
literal equal to a card token or a card line. A runner-kind word that the
table gives any reader as an alias may appear in no string literal of the
controller's non-test source outside the tables. A named block the scan
cannot find is reported.

This is a token scan over one file at a time, not Rust semantic analysis. A
diagnostic, a literal passed as an ordinary argument and anything in a unit-test
module pass. A comparison against a constant defined outside the tables, and a
card element printed from a number or assembled from pieces, are outside the
rule. The `interface_inventory` case holds its accepted and rejected controls.
Character literals that hold escapes, such as `b'\''`, `'\\'`, `b'\x7f'` and
`'\u{27}'`, are read as literals: refused where a governed block compares one,
accepted elsewhere in the source.

### Interface inventory

The offline result checks require one dependency fact for every ordered pair
of output fields. A non-function needs two reachable outputs that agree on
the source field and differ on the target; a shared-output witness must be
reachable from both named rows. Controls remove and duplicate facts, omit
witnesses and supply reachable witnesses that do not establish the claim.
Inputs absent from the row predicates, including the integrity-issue count,
are evaluated by the build script and held by its committed-copy comparison;
the offline checks do not independently recompute those facts.

The `interface_inventory` case in [interface.py](interface.py) runs the real
generator command over the checkout and over disposable copies of its declared
inputs. `--check` passes on the checkout. A stale `joins.json` is refused
without a write and repaired by a default run. Nine inventory defects are each
refused in both modes without a write: a card token that no referenced entry
supplies, a reference to no entry, a duplicate identifier, an unknown
admission kind, a base card that is not the topic addresses, a recorded
output function and a recorded row pair that the rows contradict, an entry
whose cards disagree with the references, and a card with a second trailing
newline. For the residue baseline, a member moved between classes at
unchanged totals is refused until `--refresh-residue`, a removed member is
recorded by a default run, and an expansion is recorded only with `--expand`
naming a baseline `unenumerated` entry that is gone; the control expands the
tail of `test-input read` beside the expansion the baseline already records. Malformed mutation
records and declared associations that name no entry or case are refused.

Case association is checked against independently written expectations for
argument vectors, required result fields and a submitted request file,
including the result whose fields two rows select, the forms of `test-input`,
and a test control's admitted values, missing value and repetition under
`test-input run` beside its refusal under `run`. The contract join is run
over the authored tree: it reports the seven citing nodes with what was
compared, and ten changed inventory facts are each refused with the node, the
fact and the entry named. The literal rule passes on a copy of its declared
inputs and reports each of eight edits: a comparison in `parse_arguments`, a
match arm in `cli::run`, a search in the help function, a `matches!` pattern in
the request selector reader, a card element in the renderer, an aliased word
in a diagnostic, a comparison in the `test-input` form dispatch, and a renamed
governed function.

These controls establish the checks' own behavior on constructed inputs. That
the inventory matches the definitions is established by the controller's
build script, and that the definitions govern execution by the `unit` and
`integration` suites.

### Workflow guidance and checked routes

Sandbox troubleshooting is available in `AGENTS.md`, `runner/AGENTS.md`,
`tests/AGENTS.md` and `docs/BUILD.md`. Each document explains the local workflow;
its wording and paragraph order are independent.

[`check_harness_guidance_routes`](check.py) requires exactly one nonempty
`Sandboxed automation harnesses` section in each document and links from the
root section to the other diagnostic sections. It reads each document through
[`docs/markdown_reader.py`](../../../docs/markdown_reader.py). Sections end at
the next heading of the same or higher level. Headings alone, comments, code
and other HTML cannot supply guidance; examples and images cannot supply a
route. The rule compares resolved paths and fragments, not link labels or
prose. A document the reader refuses is reported, and the other drift checks
still run.
G11 below also checks document links and their destination anchors.

The rule establishes presence and navigation, not the correctness or completeness
of the advice. Review the unchanged retry, signature-verification qualification
and limits on attribution when editing guidance.

The guidance check runs in `source_drift/runner_source_manifests_agree`, included
in the default battery. It is not a direct `build.sh` gate. Disposable-checkout
controls run the real checker: independent rewrites, paragraph reordering,
rewrapping, changed, code or wrapped link labels, routes on indented
continuation lines and routes in list content after a blank line pass; missing,
duplicated or empty sections and missing or incorrect root routes fail. Fake
guidance or routes in examples, comments or the wrong section fail, as do
routes indented after a blank line or heading, labels split by a blank line and
an inline comment containing `--`, which the reader refuses. Every touched input
is restored between controls and the restored documents must pass. Inputs and
command receipts are retained alongside the planner controls.

At the rule layer the planner keeps every policy variant for all four
documents and all three routes: rewritten, rewrapped, reordered and locally
extended bodies, a missing, duplicate, empty or headings-only section, a
removed, wrong-path, wrong-fragment, relabeled, relative-path and
outside-section route, and each restoration. It keeps the nine reader body
shapes (fenced, commented and indented bodies, fenced and commented sections,
a body after a peer or parent heading, a short fence close and a fake heading
before the real one) for one level-2 section (`AGENTS.md`) and one level-3
section (`tests/AGENTS.md`), the twelve route shapes (fenced, commented,
inline-example, image, code-label, code-label-example, wrapped, split,
indented-continuation, indented-example, indented-after-heading and
list-continuation) for one target (`runner/AGENTS.md`), and the refused
inline comment. The other documents' and targets' repetitions of those shapes
are literal expectations in [test_markdown_reader.py](test_markdown_reader.py): fences and headings,
comments, indentation with links, list continuation with a link, section
bounds after peer and parent headings, code labels, images and the refusal.

### Generator contracts

The `generator_contract` case in [generators.py](generators.py) holds these
invariants across the registered generators. Per-generator cases retain their shape,
stale-copy, marker and build-refusal controls.

The interface inventory under [controller/interface/](../../../controller/interface/README.md)
is maintained by [docs/generate_interface.py](../../../docs/generate_interface.py),
which owns `inventory.json`, `joins.json` and `residue.json` as whole files.
It also owns the request field exports,
[AdmissionField.swift](../../../runner/Sources/PWRunnerCore/AdmissionField.swift)
and [admission_fields.rs](../../../controller/src/interface/admission_fields.rs),
rendered from the field declarations in the limits manifest, two contract
surfaces and the presentation map.
Its default and `--check` runs read the committed inventory and never start
Cargo. G3's stale-copy refusal is therefore split for this generator: `--check`
refuses a stale `joins.json` or `residue.json`, a stale field export and an
inconsistent inventory, and the controller's build script refuses an
`inventory.json` that differs from what the definitions render, in the same
build and before signing. The build script also refuses a Rust field export
whose recorded input digests differ from the files in the checkout. Only
`--refresh-inventory` runs the build script and rewrites the inventory and
the field exports. That mode also refreshes the [guide section reference](../../../controller/interface/guide_section.rs) consumed by the result card.

The Rust request-field export records the digest of the entire limits manifest.
A manifest edit can therefore make the export stale even when every help entry
keeps its wording. For a scalar used on a help entry, run these commands in
order from the repository root.

```sh
tests/lib/python.sh docs/generate_limits.py
tests/lib/python.sh docs/generate_interface.py --refresh-inventory
tests/lib/python.sh docs/generate_contract_stamps.py
```

The first command updates authored spans, the second reads them for the field
exports and inventory, and the third presents the contract statements.
`make refresh` first projects the worker's C policy payload maximum, the client's Swift
reply retention, the two Rust CLI timeout defaults and the worker's exec child deadline,
attempt budget and reap grace. The limits check refuses a stale projection and
names this target. The limits case mutates the declarations and checks that
refusal preserves the inputs. After refreshing the spans, exports and contract,
the target renders the architecture figures, refreshes worker identity and checks
each consumer. The BYOXPC diagram and its table read the verify timeout. If a
Swift source under `runner/Sources` changes, refresh worker identity after
its final edit. Check each affected owner again after the last writer.
Refresh accepts a change to the run timeout value alone in the two reservation
surface goldens. Other contract shape changes require an explicit `--refresh-shapes` and review of
the diff. A compiled ABI layout mismatch produces a separate candidate for
review at the layout check. [Field export inputs](../../../docs/request_fields.py) · [Contract generation](../../../docs/contract/README.md) · [Worker identity](../../../docs/generate_worker_identity.py) · [ABI layout check](../runner_abi_layout/README.md)

The porcelain schema, [docs/porcelain.json](../../../docs/porcelain.json),
is rendered by [docs/generate_porcelain.py](../../../docs/generate_porcelain.py).
It owns Swift stored-field regions and generated Swift record writers, Rust
records and readers, and Python structural tables. The variant writer in
`PWPorcelain.swift` is hand-written. Check mode does not compare its case tags
or payload types with the schema; a mismatch surfaces only when a reader
decodes a Swift-written frame, as the `runner_unit` replays and live runs do.
The hand-written Python reader checks
wire structure independently; the existing semantic readers remain separate.
The build refuses stale generated porcelain outputs before compilation.

The footprint manifest, [docs/footprint.json](../../../docs/footprint.json),
is rendered by [docs/generate_footprint.py](../../../docs/generate_footprint.py).
Validation checks closed field sets, quantity evidence and units, observed
aftermath states on measured rows only, and defined citations.
Check citations distinguish assertions, receipt validation and compiled values;
`pins` records their reviewed scope. The `footprint_documentation` case checks
freshness, stale-copy refusal without writes, invalid manifests, region markers
and scalar spans. The build checks the footprint document before compilation.

The limits manifest is a reviewed description; production code does not load
it. Every row cites a test or rule, and a value owner must be a test in the
generator's declared owner set. A check citation's `form` identifies the kind
of definition, while its `kind` distinguishes value, boundary and path
coverage. Admission rows carry `refusal_field`: literal
`admission_failure.field` alternatives or exact indexed patterns using the
zero-based notation defined in [Limits](../../../docs/LIMITS.md#how-to-read-the-tables).
Meaning-only rows explicitly identify `request_failure.code` and the array
pattern for `request_failure.path` instead. These are reviewed emission
contracts; the generator checks nonempty text, not correspondence to emission
branches. Each `control` begins with Fixed, Flag, Derived or Not enforced.

The limits generator checks manifest citations, the technical tables, authored scalar spans and internal links in the standalone guide. Strict staging checks those inputs before copying the guide. The build checks freshness before compilation and matches the staged guide to its signed digest before packaging.

- **G1. One owner, nothing outside.** Every region (including an authored
  scalar span) and whole-file output has exactly one generator, which changes no byte outside them. A document holds
  each marker pair once, in order; a broken pair stops the generator before
  any write. Contract generation and its check also refuse, with the fixture
  unchanged, one declared region nested inside another, naming the document
  and both regions, and a contract region marker in a Markdown document
  directly under `docs/` that the presentation map does not name. The
  moved-destination control renames a destination in the map and copies the
  document to the new name: the document the map stopped naming is refused
  while it keeps its regions, and the move is accepted once they are removed.
  The scan reads markers, so it does not report a statement left in such a
  document without them.
- **G2. Idempotence.** A second run immediately after a first writes nothing.
- **G3. Check mode before signing.** Every generator has `--check`, which
  writes nothing and exits nonzero on any stale copy, and the build runs
  every generator's check before signing.
- **G4. Citations resolve.** Every citation names a repository-relative file
  that exists and a symbol that occurs in it.
- **G5. Check citations have a form and a definition.** Every check citation
  in the architecture, build, limits and footprint manifests carries a form. A `test` is defined in the cited file, in
  that file's language; a `rule` is a drift-rule function; a `control` is a
  fixture, golden, helper or compiled C control a test compares against.
  Worker-capability rows may have an empty check list, rendered as source-only
  support. Each of their check citations names its reviewed assertion scope;
  the generator requires nonempty scope text but does not verify its relevance.
  Other nodes and edges, limits, and nonempty worker check lists cite at least
  one `test` or `rule`. A common word that merely occurs in a file cannot
  satisfy a `test`.
- **G6. No self-citation.** A manifest cites neither itself nor any region or
  whole-file output of its own generator, since the generator would then
  verify text it wrote.
- **G7. Declared vocabulary.** A graph declares the fact keys its nodes and
  edges may use, in column order; an undeclared or unused key is an error.
- **G8. Durations and sizes have a reviewed owner.** The architecture manifest
  states a duration or size only through a limit placeholder; a literal one
  anywhere in the architecture manifest is an error. The footprint manifest
  owns measured, logical and source-supported quantities in its
  quantity fields; authored size/time prose reaches its document through
  `footprint.` spans or generated tables.
- **G9. Counts and values reach prose through spans.** A span is owned by one
  generator, rendered from its manifest, checked for a stale value or an
  unknown name, and authored outside every region; a copy region carries it
  as bytes. Prose does not restate arithmetic over a spanned value.
- **G10. Captions state the verified guarantee.** A generated caption or
  summary says what the generator verified about citations, presence and
  definition, and nothing stronger; it never says a test exercises, covers or
  proves a row.
- **G11. Prose citations use the rendered form and are verified.** A drift
  rule verifies, in every Markdown document it scans, the symbol behind each
  link whose text is a backticked symbol and whose target is not Markdown,
  and resolves every `#anchor` against the target's heading anchors and explicit
  `<a id>` or `<a name>` destinations.

For G9 and G11, distinguish implementation of the mechanism from its prose
coverage. The baseline records sites outside each mechanism; coverage is
complete when the baseline's entries for that invariant are empty.

G1 through G8, G10 and G11 have complete coverage within the mechanisms
described above. A surface's `checks` list is validated only as catalog suite
names, not as G5 assertion citations; it is not compared with the checks its
owners cite and selects no verification for a surface change. Its presence does
not establish a defined assertion or coverage of the surface’s behavior. G9 has a
working mechanism and partial prose coverage: the remaining sites live in
[prose_baseline.json](../../fixtures/docs/prose_baseline.json). The case reports
entries per invariant, zero included. Convert a site to a span or a symbol-form link and remove
its baseline entry in the same change. Counts without a mechanical pattern
are surveyed manually; their exact text must remain present until converted.
Literal and citation-pair entries must match the scan exactly, including
repeated occurrences. Review any baseline addition as added unverified prose.
Release preflight refuses additions or rewritten entries against the nearest
annotated release tag reachable before HEAD; if that release predates
the baseline, it reports that fact. `--report` turns a growth refusal into a
warning. This baseline is retained even when empty.

The prose scan includes `docs/*.md`, root `README.md` and `AGENTS.md`,
`controller/AGENTS.md`, `runner/AGENTS.md`, `tests/README.md`, `tests/AGENTS.md`,
and every Markdown document a generator writes. It reads each document through
[`docs/markdown_reader.py`](../../../docs/markdown_reader.py), so fenced and
indented code, comments and other HTML are not prose. A literal site is a
source line of a paragraph, heading, list item or table row, with span values
blanked. A citation pair is a backticked identifier followed by a link to a
code file that holds it, in one paragraph, heading or table cell with no
sentence end, `|` or other link between them; it is recorded as
`` `identifier` … [label](target) ``. A span marker in a scanned document sits
in a paragraph, list item or table cell, opens and closes there, and belongs to
a generator that names the document. Authored spans are processed in the
documents each generator names in its `SPAN_DOCUMENTS`. The guide receives span comments
and values only by copying its shared source. Other generated or copied
regions are opaque to the span pass. A backticked link label into a non-Markdown
file denotes a symbol; use a plain filename label for an ordinary file link.
Local links must resolve, and reference-style links are refused.

The architecture manifest uses schema version 4; limits uses schema version 2.
Each architecture graph may select a registered document, defaulting to the
manifest destination. ARCHITECTURE.md and WORKER.md are registered; unknown or
escaping destinations, duplicate output ownership and misplaced markers refuse
generation. All destinations validate and all figures render before any write.
A cluster may position its label at the top or bottom to keep crossing edge
labels legible; omitted positions preserve the existing top placement. Check citations carry
`form` (`test`, `rule`, `control`); the limits `kind` (`value`, `boundary`,
`path`) is independent. Python definitions and drift-rule calls are checked
through the AST; Rust, Swift and shell definitions use the documented source
conventions, with suite-owned catalog case IDs also accepted. These checks
locate definitions, not test assertions. The shared helpers live in
[generator_common.py](../../../docs/generator_common.py).

| Form | Allowed files | Definition convention |
| --- | --- | --- |
| `test` | `tests/suites/**`, `runner/Tests/**`, or Rust sources with `#[test]` | Python function; Rust function within three lines after `#[test]`; Swift function or run label ending in a colon; shell `test_selected` or `PW_TEST_ID`; or a case ID in the cited file's owning suite in `tests/catalog.json`. |
| `rule` | `tests/suites/source_drift/*.py` | Python function registered in the module's `RULES` table, which `main()` runs; `build_rules.py` runs its banner row first and reports the others as blocked when it fails. |
| `control` | `tests/fixtures/**`, `tests/lib/**`, `build.sh`, or C sources under `tests/` | Symbol presence; Python functions and C function-line definitions are required in those languages. |


Graphs declare ordered `node_facts` and `edge_facts`; every declared key must
be used, and every used key declared. Architecture durations and sizes use
`{limit:<id>}` placeholders, resolved through the limits loader and formatter.
The same values reach table cells and dot tooltips, and therefore SVG stamps.
Architecture exposes `graphs`, `nodes`, `edges`, `unpinned`, and per-graph
`<graph>.nodes`, `<graph>.edges`, `<graph>.kinds.<kind>` and
`documents.<lowercase-document-stem>.graphs` spans. Limits exposes `<id>.value`,
`<id>.value_unit` and, for a byte limit that is a whole number of MiB or KiB,
`<id>.binary`. Author a span outside generated/copied regions; a document may author the
same name in more than one sentence:

```html
<!-- span architecture.graphs -->4<!-- /span -->
```

The ownership control mutates inputs in disposable checkouts and compares all
files outside declared regions and whole-file outputs. Deliberate outside
writes, unresolved placeholders, invalid definitions, malformed markers,
stale spans, broken links, unlisted prose and release growth must be detected.
Refused commands must leave the checkout unchanged. Guide staging is tested
as a whole-file output, including idempotence. A stale scalar in the fixture guide must stop staging with the existing destination intact. Correcting the source lets staging copy the checked bytes.

SVG rendering failure is checked before any output publication.

### Markdown reader

[`docs/markdown_reader.py`](../../../docs/markdown_reader.py) is the only code
that imports the vendored markdown-it-py 3.0.0 and mdurl 0.1.2 in
[`tests/lib/vendor/`](../../lib/vendor/README.md). It loads them only from that
directory and refuses another copy or version. It also keeps `linkify_it`
from loading, because markdown-it-py 3.0.0 constructs it whenever it can be
imported. The parser uses the CommonMark preset with tables and without
`text_join`, so escapes and entity references stay distinguishable from
literal text. The reader refuses an inline comment containing `--`: CommonMark
0.30, which the pinned parser implements, reads such a comment as text, while
GitHub hides it.

The `markdown_reader` case is a [pytest family](../../README.md#pytest-families)
in [test_markdown_reader.py](test_markdown_reader.py). It holds the reader to
hand-written expectations for fences, indented code, list content, comments,
links and images, headings and sections, anchors, tables and line ranges. It
reads explicit anchor elements only from CommonMark HTML tokens, leaving code
examples and comments out of the destination set. Explicit anchors preserve
the duplicate suffixes computed for headings. It
runs the import guard against stand-in packages and a changed version,
compares every vendored file with its wheel's `RECORD` digest and refuses an
import of either package anywhere else.

Each item's identity is `<Group>.<function>`, followed by a label where the
function runs once per input, so each input reports its own result. The
expected structures are literals in the module; none is computed by the
reader. Items that only read text or files declare no commands. Seven items
run a real command at the engine's supervised boundary: `git ls-files '*.py'`
in the repository for the import rule, and six fresh `python -B -S -P -c`
processes for the import guard, each with its `PYTHONPATH` set by the item.
That is the number of commands the items ask for, not of the processes those
commands start. Collection imports neither the reader nor the fixture copier
and creates nothing. A temporary reader tree or stand-in package belongs to
the item that makes it: the item registers the tree before changing it, and
its fixture captures the tree again before removing it. A failed capture or
removal fails that item's teardown. When the reader itself cannot be imported,
the items that need it fail in setup. The six import-guard items then end
without the command they declare, so the family is reported unrun with
incomplete accounting, not failed; `summary.txt` carries each item's setup
diagnostic.

## Success criteria

- The check script exits 0 and prints a one-line summary of how many
  files each manifest carries.
- Any disagreement fails the suite with one line per file naming the target
  that lacks or adds it, or the target that is missing, duplicated or
  unexpected.

## Fixtures

- Source-set checks read live files. Every disposable checkout is built by
  the shared copier in [fixture_inputs.py](../../lib/fixture_inputs.py) from
  declarations: a generator's `input_paths(root)` beside its target and span
  declarations (the worker identity generator hashes its own source, so its
  adapter is the copier's), the checker's rule inputs and helper modules, the
  build entry's admitted files, or the reader's `source_files()`. Expansion
  is discovery and validation stays with the generator, so a malformed
  manifest still reaches the command that refuses it; a missing declared
  path is a refusal. The copier reports files, bytes and seconds, and each
  suite prints them. Declarations are a reviewed account of what is read,
  not a claim that every read is declared or an observation of subprocess
  reads: review new reads and imports against them. The generic generator
  fixture holds the union of the registered generators' inputs plus sentinel
  files no generator owns, and snapshots cover the whole fixture.
- The generator contract case checks each generator's declarations against
  an independently listed set of known inputs, follows a new citation, a new
  target document and a new native helper into the declarations, loads every
  helper module from inside a relocated fixture without Git in a fresh
  interpreter per generator, and shows an omitted helper refusing clearly;
  the prose scope's declaration closes over every local link destination.
  Planner isolation controls add a root-ignoring evaluator that fails the
  same expectations.
- Inventory controls build their own tree under the planner's output and in a
  temporary directory for the shell scope; the selected entries, entered
  directories and timings are retained as `inventory-controls.json`.
- Planner scenarios mutate a disposable checkout of the checker's inputs,
  build a fresh tree over it and call only the rules they name, in process,
  asserting the complete record set of each named rule (its diagnostic keys,
  or the exact messages for the Meson scenarios) and a diagnostic substring;
  the mutated inputs and `records.json` are retained per scenario, and the
  whole list runs again in reverse order and must give the same records. The
  planner scenarios use a three-pair mirror, an extra fourth pair, inferred
  literal entries, shadowing, and missing/comment-only/string-only membership
  checks; formatting and commented/string examples remain accepted. Host
  mutations check native Swift bindings and C-shim calls/lookups, accepting
  explanatory text and unrelated native APIs. Manifest mutations drop a core
  file from or add a missing file to meson.build's host target, rename the
  host and shim targets, add a dead duplicate host declaration beside a live
  one missing a file, and point the worker at a substitute file; the source
  list rule runs on real file-mode introspection and names each, and the
  restored manifest passes. Registry scenarios create and delete suite
  directories and scripts and record each created or deleted path with its
  contents. A few scenarios run the command itself: the baseline, three
  independent faults in different rules with stderr in table order, a reader
  refusal beside a host finding, the combined precondition scenario, the
  omitted-rule dispatcher and restoration, each with its exact status, the
  summary lines, stdout, stderr and `results.json`. The configured-directory controls that run `meson setup` with
  `xpc=false` on a declared copy are `preflight/native_source_controls`.

## Artifacts

`<run>` is the selected output directory: `tests/out/runs/default` for the
public command, or the explicit `PW_TEST_OUT_DIR`.

- `<run>/suites/source_drift/runner_source_manifests_agree/artifacts/check.log` and `check-results.json`
- `<run>/suites/source_drift/runner_source_manifests_agree/artifacts/planner-controls/`
- `<run>/suites/source_drift/runner_source_manifests_agree/artifacts/planner-controls/inventory-controls.json`
- `<run>/suites/source_drift/runner_source_manifests_agree/artifacts/planner-controls/<scenario>/records.json` (in-process scenarios) or `results.json`, `stdout`, `stderr` and `command.json` (entry-point and Meson scenarios)
- `<run>/suites/source_drift/runner_source_manifests_agree/artifacts/planner-controls/reversed-order.json`
- `<run>/suites/source_drift/runner_source_manifests_agree/artifacts/planner-controls/isolation-controls.json`
- `<run>/suites/source_drift/runner_source_manifests_agree/artifacts/planner-controls/host-invariance-controls.json`
- `<run>/suites/source_drift/limits_documentation/artifacts/limits.log`
- `<run>/suites/source_drift/build_contracts/artifacts/contract.log`
- `<run>/suites/source_drift/architecture_documentation/artifacts/architecture.log`
- `<run>/suites/source_drift/build_documentation/artifacts/build-rules.log`, `build-rules-results.json` and `build.log`
- `<run>/suites/source_drift/<case>/artifacts/<module>-receipts.json` for each unittest module
- `<run>/suites/source_drift/generator_contract/artifacts/generators.log`
- `<run>/suites/source_drift/markdown_reader/family.json`, `summary.txt`, `selection.json`, `phases.jsonl`, `operations.jsonl`, `ownership.json` and `pytest.txt`
- `<run>/suites/source_drift/markdown_reader/artifacts/inputs/` for each item's input snapshots and `artifacts/commands/<identity>/launch-NNN/` for each command's `command.json`, `stdout` and `stderr`

### Receipts

Every case except the `markdown_reader` family writes receipts through
[receipts.py](../../lib/receipts.py), schema version 2. The file contains `schema_version`, `case`, `mode`, `ok`,
`complete` and `controls`. `complete` stays false while execution is in progress
or after an abort. A finished suite with failing assertions is complete and
has `ok: false`.

A planner control names its `scenario`, `mode`, owner `rules`, `changed`
inputs, expected and actual records, output paths and monotonic elapsed time.
Unittest controls name their full `test` ID and mode, expect a passing test,
and record the actual status, assertion/error text, each subtest's identity
and status, elapsed time, `inputs` and `launches`. Failed subtests belong to
their parent test; setup and cleanup failures also produce a test receipt.

Unittest `inputs` point to snapshot JSON files beneath
`<module>-receipts-evidence/`. Paths are relative to the receipt's directory.
Each snapshot names its original root, observation label, complete selected
path map, changed paths since the previous observation, bytes and elapsed time.
File entries name content-addressed blobs and modes; symlinks record their
targets, and missing or unreadable files remain explicit. The test source is
retained as an input. Fixture helpers register disposable input trees; live
checkouts and native fixtures register explicit file sets to exclude build
products. Subtests, command boundaries and fixture cleanup capture their current
state. These observations cover registered inputs, not an audit of filesystem
reads. Git metadata is outside whole-fixture receipt snapshots.

`launches` records direct commands at the case's explicit command wrappers:
argv, working directory, selected test environment settings, input snapshot
paths, output paths, status, return code and elapsed time. A pending launch is
written before execution; timeout and launch errors retain the available output
and leave an attempted-launch record. Inherited environment values outside the
documented test settings are not copied. Helpers invoked internally and children
started by Meson, compilers or build scripts are outside this wrapper count;
it is not an OS process census. Test assertions own command expectations; the
receipt records their outcome, while planner scenarios carry explicit record
expectations. Command output is retained before temporary inputs are cleaned.
The planner's `controls.json` begins with the fixture's file, directory, byte
and second counts; the unittest suites write `<module>-receipts.json` with one
control per test and print each test's elapsed time, each generator command's
elapsed time and return code, and each fixture copy and snapshot with its file
and byte counts; `check-results.json` and `build-rules-results.json` are the
checker's and the build rules' result records for the live tree.
The generator-contract case exercises the receipt boundary with failing and
passing subtests, test and cleanup errors, changed/deleted/symlink inputs,
captured output, nonzero commands, a timeout and a failed launch.

The `markdown_reader` family writes no receipts file. The engine records each
item's setup, call and teardown outcome and diagnostic in `phases.jsonl`, and
each command's working directory, selected environment settings, return code
and settlement in `operations.jsonl`, with its argv in the command's
`command.json`.
Each item's snapshots use the snapshot format above under
`artifacts/inputs/<NNNN>-evidence/`, with blobs kept per item: the collected
sources, then each registered tree as registered, before each command, after
each phase in which it exists and before its fixture removes it.

## Run

```
./tests/run.sh --suite source_drift
```

No build required; the manifest reader needs Meson on `PATH` for
`runner_source_manifests_agree`, which the catalog declares as equipment. The
`markdown_reader` family needs the pinned test packages that
`tests/setup-pytest.sh` provisions; the dispatcher adds that requirement to
every pytest family. The `limits_documentation` case checks
[docs/limits.json](../../../docs/limits.json), generated tables (the limits
tables and the failure contract's scenario matrix rendered from
`tests/fixtures/comparison/matrix.json`), the guide's scalar spans and its internal links. The `generator_contract` case checks local links in its selected documents. The staging controls exercise stale scalars, missing anchors and companion links and check the existing destination on refusal. The control showing stale guide

content stopping the build before signing or output creation is
`preflight/build_entry_controls`. The suite does
not compare production constants: those checks belong to `runner_abi_layout`,
`runner_unit` and the Rust unit tests. See the
[documentation guidance](../../../docs/AGENTS.md#editing-limits-and-the-published-guide)
and [limit-change verification guidance](../../AGENTS.md#verify-a-limit-change).

The `build_contracts` case checks the declared roots, files and suffixes against
the public inputs statement. It derives a pinned digest for a literal tree,
checks selection and framing on a tree built from the statement, and exercises
directory-listing, entry-inspection and file-read refusals. It also checks clean annotated
release identity against actual tagged bytes (including index-hidden edits), incidental-file exclusion, Swift context agreement, environment-override refusal and the pre-signing source guard.
It exercises derived surface stamps in disposable tagged repositories: pending
release rendering, tagged reproduction, golden and normative edits, unrelated
prose and retained removal rows, stamped source copies and no-tags clones, and independent reservation/selector, reservation-limit and host-wire surface mutations. Full stamp verification requires reachable annotated release history. The uniform generator controls establish
read-only checking, idempotence and output ownership. Surface shape goldens are
recollected with `docs/generate_contract_stamps.py --refresh-shapes` and reviewed.
The early build-refusal controls, including stale stamp tables, the native
builder check and the make entry, are `preflight/build_entry_controls`.
The [surface tree](../../../docs/contract/README.md) owns public meaning;
[REQUEST](../../../docs/REQUEST.md), [RESPONSE](../../../docs/RESPONSE.md) and
the named [ARCHITECTURE protocols](../../../docs/ARCHITECTURE.md) present complete
statements. [CONTRACT](../../../docs/CONTRACT.md) retains identity, history,
shared definitions and the trace indexes. The contract generator owns explicit
regions in these documents and commitment lists in the implementation tours;
their surrounding authored prose remains separately maintained.

The authoring controls exercise legal node nesting, field joins, typed
references, applicability narrowing, explicit check order, effect scope,
evidence grades and the free-text ratchet. They distinguish retained records
from withheld assessments and public meanings from supporting metadata.
Presentation controls preserve every field anchor and meaning, nullable versus
omitted fields and serialization exceptions, field-local obligations, expression
grouping and complete operands. The reading key defines the compact forms;
first-match order, narrowed contexts and subordinate scopes retain their controls.
Support rendering controls keep grades, assertions, contexts and limits local
while rendering citations and execution provenance in reciprocal CONTRACT entries.
They cover each grade, self and subtree scope, multiple owners of a claim and
compact table rows; the authored tree supplies an exact-once route check for
every owner. Every node anchor occurs exactly once across the Markdown
documents directly under `docs/` on disk, and a copy of a home whose region
markers were stripped is caught. Each routed statement checked for scope must lie between its own rule
anchor and the next contract anchor; the same sentence moved under an unrelated
final heading is refused. A keyword heuristic, not a reading of meaning,
requires each input-record field whose presence renders `as defined below` to
name required, optional, omit, omission, null, absent, absence or default in
its meaning; a meaning without one is refused. Supporting metadata remains outside the public payload. The
changed-item index control requires a record declared in the tree to be
labelled an authored record declaration and an imported record an imported
one.
The record-reader controls mutate source declarations and serialization forms;
unrecognized forms refuse instead of supplying guessed types. Retained-reader
controls use independent preimages for legacy regions and public snapshots,
including missing-input and malformed-history refusals. These constructed
controls establish generator behavior; their fixture rules are test inputs.

Example-extraction controls give an example node an overlaid Rust source and
require the parsed document in its public payload and rendering in place of
its citation. They refuse, naming the source: an absent or merely mentioned
symbol, two definitions, an ordinary or wider-delimited string, text that is
not a JSON object, a `contract` or `_test_overrides` member, a controller
selection key and an unknown top-level member. A member path selects one
object of the request after the whole constant is checked; controls refuse an
empty or non-path member, a missing key or index, a scalar or array target and
a fragment member outside its subject's record. The `generator_contract` case
edits the controller's example constant in a disposable copy of the declared
inputs: the real check refuses the stale contract and snapshot and writes
nothing, regeneration then moves the rendered contract, the `request` surface
payload and the build identity, and a forbidden member is refused by both
checking and generation.

The `build_contracts` case also checks the generated host/worker source
identity and exercises relocation, deterministic regeneration, stale generated values, malformed
markers, automatic helper discovery, layout edits and both handshake edits.
The identity changes on protocol implementation edits even when geometry does
not change. Runtime mismatch refusal is covered by `runner_c_worker_harness`
and the `runner_unit` host-driver control.

The `architecture_documentation` case checks
[docs/architecture.json](../../../docs/architecture.json) against the dot
files, SVG stamps and generated table regions of
[docs/ARCHITECTURE.md](../../../docs/ARCHITECTURE.md) and
[docs/WORKER.md](../../../docs/WORKER.md). The generator refuses
a node or edge whose cited source file or symbol does not exist, or whose
check lacks an allowed definition and form; controls exercise broken
citations, unknown references, duplicate ids, stale dot text, a stale table, a
stale SVG stamp, regeneration without Graphviz, idempotence and refusal before
any write. Routing controls move a graph between documents, test stale copies
in both destinations and reject misplaced or broken second-document markers.
The ownership control fails rendering on the last graph after earlier renders
have completed with controlled SVG text (no Graphviz prerequisite), and requires both documents and every figure to remain unchanged.
An SVG is checked by the stamp naming the hash of its dot text, so
the check needs no Graphviz; rendering does.

The `build_documentation` case checks [docs/build.json](../../../docs/build.json)
against the dot file, SVG stamp and generated table regions of
[docs/BUILD.md](../../../docs/BUILD.md), and runs the grounding rules in
[build_rules.py](build_rules.py), which parse `build.sh` and compare its
banner order with each step's fresh-mode condition, refusal messages,
statuses and steps, knob values, signing calls and helper invocations with
their subcommands with the manifest, compare the Makefile's build entry, the
Meson assertion family (one manifest row carrying the shared message
template and every asserted option in `meson.build`'s order) and the signed
inventory (against `EXECUTABLES`, the evidence generator and the README), and
require the baseline in `tests/fixtures/docs/build_baseline.json` to list
exactly the refusals without a behavioral or helper control. Those rules form
the one gated table: the banner row runs first, because the other nine map
records to steps through it, and when it reports or cannot parse its inputs
they are reported as blocked by it and never called; once it is clean, a later
row's input failure blocks that row alone, and the command's status stays
0/1. A control exercises a banner mismatch beside a knob mismatch, repairs
each in turn, an unparseable script and a corrupt baseline. Controls mutate
a disposable copy of the script (a reordered or removed banner, a banner
moved out of its fresh-mode condition, an added, removed or moved refusal, a
changed status, a renamed knob, a removed or moved signing call, a moved
helper, a changed helper subcommand), its neighbours (a Meson option added,
removed or reordered, the family's template, the Makefile's build banner, the
three inventories, the baseline) and the forms the parser refuses (a banner
in a function, a refusal without an exit, an elif, an unknown codesign form),
and each must be named by its rule. The controls that configure Meson to
show the policy and output-target assertions refusing are
`preflight/native_policy_controls`; this case needs no Meson. Agreement is textual: it does not establish that a refusal fires
or precedes the operation it protects; the manifest's behavioral and helper
citations and the baseline carry that distinction, and release preflight
refuses a grown baseline.

### Direct Python ancestry

`direct_python_start` checks the Python commands in `build.sh`,
`tests/lib/checkout_lock.sh`, `tests/run.sh`, `tests/lib/python.sh`,
`tests/accept-release.sh` and the Makefile, refusing `/usr/bin/python3`,
`env python3` and bare `python3` invocations. It also requires the three
build-control wrappers to start with `#!/usr/bin/env -S ${PW_PYTHON} -B`.
Disposable copies with each forbidden invocation or a changed wrapper line
must fail; restored copies and comments pass. Leaf Python scripts are outside
this check. Each check reads one file's lines: the controls hand every
forbidden ancestry form to the shim check, every malformed start to the start
check, the resolver mutations and the wrapper shebangs to theirs, and the
accepted forms to all of them, without rescanning a tree; one full scan of a
copied checkout establishes that discovery dispatches an entry point, a suite
script, a wrapper and a newly added script to their checks, each named once.
Its shell inventory is the pruned test-shell scope described under the
invariants, checked against a fixture of its own. Runtime preservation and contained resolver refusals belong to
`preflight/build_provenance_controls` and `build_contracts`.

### Porcelain structural reader

`porcelain_codec` feeds manually assembled binary values to
[the independent Python reader](../../lib/porcelain.py). Controls reject wrong
kinds and widths, signed and unsigned range overflow, duplicate or unordered
tags and map keys, conditional fields carried without a guard, unknown records and variant cases, invalid UTF-8, truncated
or trailing bytes, impossible collection counts, stale fingerprints and excess
depth. Positive controls distinguish absent fields, explicit public nulls and
zero, preserve full-width integers and spell uninterpreted bytes by each
field's declared base64 or hexadecimal projection, refusing a byte field that
declares none.
A manually assembled current root record also preserves conflicting observations
and an unsupported semantic version; the separate semantic reader refuses that
version. These establish structural admission, not witness semantics or native behavior.
The same case runs the generator in disposable fixtures containing its declared
inputs and output owners. Literal malformed IDs, variants, recursive and deep
models, conditional rules that name a path form or another dependent as guard,
ambiguous JSON variant types, extra variant-case keys, byte fields without a
declared projection, duplicate JSON keys and an unreadable late output must refuse without
changing any fixture bytes. Each structural change (an optional field added, a
field dropped, renumbered or retyped, an unknown record) and each presentation
rule the wire identity covers (a field's public name, its null rule or byte
projection, the order of a record's path forms, a conditional-null rule, a
variant case name and a root key) must change every codec output and the
fingerprint; restoring only the old Rust output must make check mode refuse
without writing. The independent Python reader separately rejects the old fingerprint.
These controls establish schema and stale-output admission without compiling a
native artifact.

The retained log is `suites/source_drift/porcelain_codec/artifacts/porcelain.log`.

Development and strict generation check the standalone guide's scalar spans and public stamp table alongside the technical outputs. A staged receipt binds the guide digest and the build identity. Changed technical outputs, companion links and incomplete or inconsistent receipts are refused. Constructed release sources regenerate their limits and spans before tagging with [the fixture helper](../../lib/contract_fixture.py). Its controls refuse to run a generator in the checkout or a script outside the constructed root.

The release-baseline subcases use
such a source, so the grown and rewritten baselines are each the only refusal
and the others report none.
