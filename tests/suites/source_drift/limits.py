"""Guard generated documentation (limits, matrix table, shared rules), inventory validation, and local docs links."""
import copy
import importlib.util
import json
import re
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'docs'))
sys.path.insert(0, str(ROOT / 'tests/lib'))
import receipts  # noqa: E402
import fixture_inputs  # noqa: E402
import markdown_reader  # noqa: E402
spec = importlib.util.spec_from_file_location('generate_limits', ROOT / 'docs/generate_limits.py')
generator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generator)

class LimitsDocumentationTests(receipts.TestCase):
    def setUp(self):
        self.manifest = json.loads((ROOT / 'docs/limits.json').read_text())
        self.document = (ROOT / 'docs/LIMITS.md').read_text()
        self.contract = (ROOT / generator.CONTRACT_NAME).read_text()
        self.guide = (ROOT / 'docs/PolicyWitness.md').read_text()

    def checkout(self):
        directory = tempfile.TemporaryDirectory(prefix='pw-guide-')
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        copied = fixture_inputs.copy_declared(ROOT, root, fixture_inputs.generator_inputs(ROOT, 'limits'))
        print(f'fixture: {copied.files} files, {copied.bytes} bytes, {copied.seconds:.3f} s')
        self.track_inputs(root)
        return root

    def command(self, root, *args):
        if root == ROOT:
            self.track_inputs(root, fixture_inputs.generator_inputs(root, 'limits'))
        start = time.perf_counter()
        result = self.run_command([sys.executable, '-B', '-S', str(root / 'docs/generate_limits.py'), *([] if root == ROOT else ['--publication']), *args],
                                cwd=root, capture_output=True, text=True, timeout=10)
        print(f'command: {" ".join(args)} rc={result.returncode} {time.perf_counter() - start:.3f} s')
        return result

    def load(self, data):
        with tempfile.TemporaryDirectory(prefix='pw-limits-') as directory:
            path = Path(directory) / 'limits.json'
            path.write_text(json.dumps(data))
            self.evidence.capture(path.parent, [path.name], 'manifest mutation')
            return generator.load_limits(path)

    def test_document_is_current(self):
        limits = self.load(self.manifest)
        self.assertEqual(self.document, generator.update_document(self.document, limits))
        generator.validate_guide(self.guide)
        result = self.command(ROOT, '--check', '--publication')
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_contract_sources_render_public_spans_and_leave_support_and_examples(self):
        root = self.checkout()
        name = 'docs/contract/zz-limit-control.surface.md'
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        text = '''# Scalar control {scalar: surface}

Public allowance <!-- span limits.step_id.value -->STALE_PUBLIC<!-- /span --> UTF-8 bytes.

```contract
free.effect: Retain <!-- span limits.step_id.value -->STALE_FREE<!-- /span --> UTF-8 bytes.
context: "Metadata <!-- span limits.unknown -->unchanged<!-- /span -->"
```

## Evidence owner {support: owner}

Support <!-- span limits.unknown -->unchanged<!-- /span -->.

```contract
free.effect: Owner metadata <!-- span limits.unknown -->unchanged<!-- /span -->.
```

## Public example {example: example}

```text
<!-- span limits.unknown -->unchanged<!-- /span -->
```

<!-- BEGIN GENERATED FALSE_SOURCE_CLAIM -->
An authored source still has <!-- span limits.step_id.value -->STALE_PUBLIC<!-- /span --> UTF-8 bytes.
<!-- END GENERATED FALSE_SOURCE_CLAIM -->
'''
        path.write_text(text)
        nested_name = 'docs/contract/nested/ignored.surface.md'
        nested = root / nested_name
        nested.parent.mkdir()
        nested.write_text('Value <!-- span limits.unknown -->unchanged<!-- /span -->.\n')
        self.track_inputs(root, [name, nested_name])
        self.assertIn(name, generator.span_documents(root))
        self.assertIn(name, generator.input_paths(root))
        self.assertNotIn(nested_name, generator.span_documents(root))
        self.assertNotIn(nested_name, generator.input_paths(root))

        destination = root / 'staged-guide.md'
        destination.write_text('previous staged guide')
        before = {p: p.read_bytes() for p in root.rglob('*') if p.is_file()}
        for args in (('--check',), ('--stage-guide', str(destination))):
            result = self.command(root, *args)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(name, result.stderr)
            self.assertIn('stale span limits.step_id.value', result.stderr)
            self.assertEqual({p: p.read_bytes() for p in before}, before)
        result = self.command(root)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([line for line in result.stdout.splitlines() if line.startswith('wrote ')],
                         [f'wrote {name}'])
        value = next(row['value'] for row in self.manifest['limits'] if row['id'] == 'step_id')
        expected = text.replace('STALE_PUBLIC', str(value)).replace('STALE_FREE', str(value))
        self.assertEqual(path.read_text(), expected)
        self.assertEqual(nested.read_bytes(), before[nested])
        result = self.command(root, '--check')
        self.assertEqual(result.returncode, 0, result.stderr)
        original_mtime = path.stat().st_mtime_ns
        repeated = self.command(root)
        self.assertEqual(repeated.returncode, 0, repeated.stderr)
        self.assertFalse(any(line.startswith('wrote ') for line in repeated.stdout.splitlines()))
        self.assertEqual(path.stat().st_mtime_ns, original_mtime)

        path.write_text(expected.replace('limits.step_id.value', 'limits.unknown', 1))
        before = {p: p.read_bytes() for p in root.rglob('*') if p.is_file()}
        for args in (('--check',), ()):
            result = self.command(root, *args)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('unknown span limits.unknown', result.stderr)
            self.assertEqual({p: p.read_bytes() for p in before}, before)

    def test_matrix_table_equals_the_generator_output_for_every_fixture_row(self):
        rows = generator.load_matrix(ROOT / generator.MATRIX_NAME)
        self.assertEqual(self.contract, generator.update_contract(self.contract, rows))
        region = self.contract.split(generator.MATRIX_START)[1].split(generator.MATRIX_END)[0]
        table, = markdown_reader.parse(region).tables
        self.assertEqual([cells[0].text for cells in table.rows], [row['id'] for row in rows])

        def shown(cell):
            return cell.text, cell.code

        def expected(markup):
            inline = markdown_reader.parse(markup).inlines[0]
            return inline.text, inline.code
        for row, cells in zip(rows, table.rows):
            self.assertEqual([shown(c) for c in cells[1:3]], [expected(row['specimen']), expected(row['scenario'])], row['id'])
            self.assertEqual(shown(cells[3]), (row['query'], [row['query']]), row['id'])
            self.assertEqual(shown(cells[-1]), expected(row['control']), row['id'])
            limitations = row['comparison']['limitations']
            self.assertEqual(shown(cells[9]), (', '.join(limitations), limitations) if limitations else ('—', []), row['id'])

    def test_matrix_fixture_rejects_rows_the_table_cannot_render(self):
        rows = json.loads((ROOT / generator.MATRIX_NAME).read_text())
        mutations = [
            lambda d: d['rows'].append(copy.deepcopy(d['rows'][0])),
            lambda d: d['rows'][0].pop('control'),
            lambda d: d['rows'][0]['comparison'].pop('order'),
            lambda d: d['rows'][0]['comparison'].update(limitations='none'),
            lambda d: d.update(rows=[]),
        ]
        for mutate in mutations:
            data = copy.deepcopy(rows)
            mutate(data)
            with tempfile.TemporaryDirectory(prefix='pw-matrix-') as directory:
                path = Path(directory) / 'matrix.json'
                path.write_text(json.dumps(data))
                self.evidence.capture(path.parent, [path.name], 'manifest mutation')
                with self.assertRaises(ValueError):
                    generator.load_matrix(path)

    def test_check_and_staging_refuse_stale_or_incomplete_documents_without_writing(self):
        root = self.checkout()
        guide = root / 'docs/PolicyWitness.md'
        destination = root / 'staged.md'
        destination.write_bytes(b'previous')
        for label, change in [
            ('stale value', self.guide.replace('64 bytes<!-- /span -->', '63 bytes<!-- /span -->', 1)),
            ('companion file', self.guide + '\n[lookup](REQUEST.md)\n'),
            ('missing heading', self.guide + '\n[lookup](#missing-heading)\n'),
            ('reference', self.guide + '\n[lookup]: LIMITS.md\n'),
            ('image', self.guide + '\n![image](missing.png)\n'),
        ]:
            with self.subTest(label=label):
                self.assertNotEqual(change, self.guide)
                guide.write_text(change)
                outcome = self.command(root, '--stage-guide', str(destination))
                self.assertNotEqual(outcome.returncode, 0)
                self.assertEqual(guide.read_text(), change)
                self.assertEqual(destination.read_bytes(), b'previous')
        guide.write_text(self.guide)
        result = self.command(root, '--stage-guide', str(destination))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(destination.read_bytes(), guide.read_bytes())

    def test_every_value_has_an_exercised_owner(self):
        # Each of these tests compares its declared inventory IDs with its
        # actual checked IDs. An arbitrary source reference cannot stand in.
        owners = {
            'tests/suites/runner_abi_layout/limits.py',
            'tests/suites/runner_c_worker_harness/check_sysctl.py',
            'runner/Tests/PWRunnerCoreTests/LimitsContractTests.swift',
            'runner/Tests/PWRunnerCoreTests/ReservationAdmissionTests.swift',
            'controller/src/run_flow.rs',
            'controller/src/request_patch.rs',
            'controller/src/runner_client.rs',
            'controller/src/porcelain.rs',
            'controller/src/bin/sbpl-check.rs',
            'controller/src/runner_manager.rs',
            'controller/src/runner_commands.rs',
        }
        for row in self.manifest['limits']:
            paths = {ref['path'] for ref in row['checks'] if ref['kind'] == 'value'}
            self.assertTrue(paths and paths <= owners, row['id'])

    def test_stale_and_missing_blocks_are_detected(self):
        limits = self.load(self.manifest)
        doc = markdown_reader.parse(self.document)
        section = doc.section('Specimen admission')
        cell, = [row[1] for table in doc.tables if section.holds(table.lines)
                 for row in table.rows if row[0].code == ['policy_source']]
        count, unit = cell.text.split(' ', 1)
        lines = self.document.splitlines(keepends=True)
        line = cell.lines[0]
        self.assertEqual(lines[line].count(cell.text), 1)
        lines[line] = lines[line].replace(cell.text, f"{int(count.replace(',', '')) + 1:,} {unit}")
        stale = ''.join(lines)
        self.assertNotEqual(self.document, stale)
        self.assertEqual(generator.update_document(stale, limits), self.document)
        for broken in [self.document.replace(generator.END, ''), self.document + generator.START]:
            with self.assertRaises(ValueError):
                generator.update_document(broken, limits)

    def test_policy_source_projection_refuses_stale_or_unrepresentable_input_without_writing(self):
        import policy_source
        root = self.checkout()
        header = root / policy_source.HEADER
        original = header.read_text()
        declaration, = [line for line in original.splitlines() if line.startswith('#define PW_POLICY_SOURCE_MAX_BYTES ')]
        changed = '#define PW_POLICY_SOURCE_MAX_BYTES ' + str(policy_source.maximum(original) + 1) + 'u'
        for replacement, diagnostic in [
            (changed, 'make refresh'),
            ('', 'one definition'),
            (declaration + '\n' + declaration, 'one definition'),
            ('#define PW_POLICY_SOURCE_MAX_BYTES 4294967295u', 'representable'),
        ]:
            with self.subTest(replacement=replacement):
                header.write_text(original.replace(declaration, replacement))
                before = fixture_inputs.snapshot(root)
                result = self.command(root, '--check')
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertIn(diagnostic, result.stderr)
                self.assertEqual(fixture_inputs.snapshot(root), before)

    def test_cli_timeout_changes_are_independent_and_checks_preserve_inputs(self):
        import cli_timeouts as timeouts
        root = self.checkout()
        source = root / timeouts.RUST
        original = source.read_text()
        values = timeouts.defaults(original)
        for command in ('Run', 'Verify'):
            arm = re.compile(rf'(pub const fn default_ms\b[^}}]*?Self::{command}\s*=>\s*)[0-9_]+')

            def with_value(literal):
                mutated, count = arm.subn(lambda match: match[1] + str(literal), original)
                self.assertEqual(count, 1, command)
                return mutated

            changed = 2 if values[command] == 1 else values[command] - 1
            for literal, diagnostic in [(str(changed), 'make refresh'), ('0', 'positive'),
                                        ('1\n + 1', 'decimal literal'), (str(2**63), 'representable')]:
                with self.subTest(command=command, literal=literal):
                    source.write_text(with_value(literal))
                    before = fixture_inputs.snapshot(root)
                    result = self.command(root, '--check')
                    self.assertEqual(result.returncode, 1, result.stderr)
                    self.assertIn(diagnostic, result.stderr)
                    self.assertEqual(before, fixture_inputs.snapshot(root))
            source.write_text(with_value(changed))
            projected = timeouts.projections(root)
            def cases(text):
                return {case['id']: case for case in json.loads(text)['cases']}
            old = cases((root / timeouts.CASES).read_text())
            new = cases(projected[timeouts.CASES])
            self.assertEqual([key for key in old if old[key] != new[key]], ['help.runner'] if command == 'Verify'
                             else ['help.run', 'run.no_arguments', 'test_input.run.no_arguments'])
            self.assertEqual(projected[timeouts.SWIFT] != (root / timeouts.SWIFT).read_text(), command == 'Run')

    def test_exec_allowance_changes_are_independent_and_checks_preserve_inputs(self):
        import exec_timing
        root = self.checkout()
        header = root / exec_timing.HEADER
        original = header.read_text()
        rows, margin = exec_timing.allowances(original)
        window = rows['exec_attempt_budget'] + margin

        def define(name, body):
            mutated, count = re.subn(rf'^(#define {name}[ \t]+)[^\n]*$', lambda match: match[1] + body, original, flags=re.M)
            self.assertEqual(count, 1, name)
            return mutated

        child, grace = 'PW_EXEC_CHILD_DEADLINE_MS_DEFAULT', 'PW_EXEC_REAP_GRACE_MS'
        margin_name, budget = 'PW_EXEC_ATTEMPT_BUDGET_MARGIN_MS', exec_timing.BUDGET
        duplicate = original.replace(f'#define {grace}', f'#define {grace} 1L\n#define {grace}', 1)
        for label, mutated, diagnostic in [
            ('child resized', define(child, f"{rows['exec_child_wait'] + 1}L"), 'make refresh'),
            ('child zero', define(child, '0L'), 'positive'),
            ('child expression', define(child, '(5 * 2000L)'), 'decimal long literal'),
            ('child continued', define(child, f"{rows['exec_child_wait']}L \\\n    + 1L"), 'decimal long literal'),
            ('child commented', define(child, f"{rows['exec_child_wait']}L /* ms */"), 'decimal long literal'),
            ('margin resized', define(margin_name, f'{margin + 1}L'), 'make refresh'),
            ('margin leaves no budget', define(margin_name, f'{window}L'), 'positive'),
            ('margin exceeds the window', define(margin_name, f'{window + 1}L'), 'positive'),
            ('budget literal', define(budget, f"{rows['exec_attempt_budget']}L"), 'must be (PW_WORKER_WINDOW_MS'),
            ('window resized', define('PW_WORKER_WINDOW_MS', f'{window + 1}L'), 'make refresh'),
            ('grace resized', define(grace, f"{rows['exec_reap_grace'] + 1}L"), 'make refresh'),
            ('grace unconvertible', define(grace, f'{exec_timing.LONGEST_MS + 1}L'), 'positive'),
            ('grace duplicated', duplicate, 'one definition'),
            ('grace absent', re.sub(rf'^#define {grace}\b[^\n]*\n', '', original, flags=re.M), 'one definition'),
        ]:
            with self.subTest(label=label):
                self.assertNotEqual(mutated, original)
                header.write_text(mutated)
                before = fixture_inputs.snapshot(root)
                result = self.command(root, '--check')
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertIn(diagnostic, result.stderr)
                self.assertEqual(before, fixture_inputs.snapshot(root))

        def values(text):
            return {row['id']: (row['value'], row.get('margin_ms')) for row in json.loads(text)['limits']}
        manifest = root / exec_timing.MANIFEST
        data = json.loads(manifest.read_text())
        budget_row, = [row for row in data['limits'] if row['id'] == 'exec_attempt_budget']
        wording = 'Between these two defaults the nominal margin is {margin_ms} ms.'
        budget_row['behavior'] = wording
        manifest.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')
        current = values(manifest.read_text())
        header.write_text(original)
        self.assertEqual(exec_timing.projections(root)[1][exec_timing.MANIFEST], manifest.read_text())
        self.assertIn(wording.replace('{margin_ms}', f'{margin:,}'),
                      generator.render_coverage(generator.load_limits(manifest, root)))
        swift = (root / exec_timing.SWIFT_TEST).read_text()
        for name, body, moved, moves_swift in [
            (child, f"{rows['exec_child_wait'] + 1}L", 'exec_child_wait', False),
            (margin_name, f'{margin + 1}L', 'exec_attempt_budget', True),
            (grace, f"{rows['exec_reap_grace'] + 1}L", 'exec_reap_grace', False),
        ]:
            with self.subTest(projected=name):
                header.write_text(define(name, body))
                expected, projected = exec_timing.projections(root)
                after = values(projected[exec_timing.MANIFEST])
                self.assertEqual([key for key in current if current[key] != after[key]], [moved])
                self.assertEqual(after[moved][0], expected[moved])
                self.assertEqual(after[moved][1] != current[moved][1], moves_swift)
                self.assertEqual(projected[exec_timing.SWIFT_TEST] != swift, moves_swift)
                if moves_swift:
                    self.assertEqual(after[moved][1], margin + 1)
                    self.assertIn(wording, projected[exec_timing.MANIFEST])
                    rendered = generator.render_coverage(self.load(json.loads(projected[exec_timing.MANIFEST])))
                    self.assertIn(wording.replace('{margin_ms}', f'{margin + 1:,}'), rendered)
        # The window is the host's to own: the budget row moves, the margin's two copies stay.
        header.write_text(define('PW_WORKER_WINDOW_MS', f'{window + 1}L'))
        expected, projected = exec_timing.projections(root)
        after = values(projected[exec_timing.MANIFEST])
        self.assertEqual(after['exec_attempt_budget'], (rows['exec_attempt_budget'] + 1, current['exec_attempt_budget'][1]))
        self.assertEqual(projected[exec_timing.SWIFT_TEST], swift)

    def test_reply_retention_projection_refuses_stale_or_malformed_declarations_without_writing(self):
        import reply_retention
        root = self.checkout()
        source = root / reply_retention.SWIFT
        original = source.read_text()
        value = reply_retention.maximum(original)
        declaration = f'    static let runnerReplyBytes = {value:_}'
        self.assertEqual(original.count(declaration + '\n'), 1)
        # Another valid value, whatever this checkout's maximum is.
        resized = value - 1 if value == reply_retention.LARGEST else value + 1
        for replacement, diagnostic in [
            (f'    static let runnerReplyBytes = {resized:_}', 'stale client reply retention in'),
            ('', 'has no declaration'),
            (declaration + '\n' + declaration, '2 declarations'),
            ('    static let runnerReplyBytes = 92 * 1024 * 1024', 'one decimal integer literal'),
            (declaration + '\n        + 1', 'one decimal integer literal'),
            (declaration + '\n    // continued below\n        + 1', 'one decimal integer literal'),
            (f'    static var runnerReplyBytes = {value}', 'one decimal integer literal'),
            ('    static let runnerReplyBytes = 0x5C00000', 'one decimal integer literal'),
            ('    static let runnerReplyBytes = 0', 'a retained byte count must be 1 through'),
            ('    static let runnerReplyBytes = 4_294_967_296', 'a retained byte count must be 1 through'),
        ]:
            with self.subTest(replacement=replacement):
                source.write_text(original.replace(declaration, replacement, 1))
                before = fixture_inputs.snapshot(root)
                result = self.command(root, '--check')
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertIn(diagnostic, result.stderr)
                self.assertIn('run make refresh' if diagnostic.startswith('stale') else 'runnerReplyBytes', result.stderr)
                self.assertEqual(fixture_inputs.snapshot(root), before)
        # Refresh writes the three copies and nothing else, and a second run writes nothing.
        source.write_text(original.replace(declaration, f'    static let runnerReplyBytes = {resized:_}', 1))
        before = fixture_inputs.snapshot(root)
        script = [sys.executable, '-B', '-S', str(root / 'docs/reply_retention.py')]
        self.assertEqual(self.run_command(script, cwd=root, capture_output=True, text=True, timeout=10).returncode, 0)
        after = fixture_inputs.snapshot(root)
        changed = sorted(name for name in before.keys() | after.keys() if before.get(name) != after.get(name))
        self.assertEqual(changed, sorted([reply_retention.RUST, reply_retention.PYTHON, reply_retention.MANIFEST]))
        manifest = json.loads(after[reply_retention.MANIFEST])
        self.assertEqual([row['value'] for row in manifest['limits'] if row['id'] == reply_retention.ROW], [resized])
        self.assertIn(f'pub(crate) const REPLY_CAPTURE_BYTES: usize = {resized:_};\n'.encode(), after[reply_retention.RUST])
        self.assertIn(f'\nREPLY_BYTES = {resized:_}\n'.encode(), after[reply_retention.PYTHON])
        for name in before:
            if name not in changed:
                continue
            lines = [(a, b) for a, b in zip(before[name].splitlines(), after[name].splitlines()) if a != b]
            self.assertEqual(len(lines), 1, name)
            self.assertEqual(len(before[name].splitlines()), len(after[name].splitlines()), name)
        modified = {name: (root / name).stat().st_mtime_ns for name in after}
        self.assertEqual(self.run_command(script + ['--check'], cwd=root, capture_output=True, text=True, timeout=10).returncode, 0)
        self.assertEqual(self.run_command(script, cwd=root, capture_output=True, text=True, timeout=10).returncode, 0)
        self.assertEqual(fixture_inputs.snapshot(root), after)
        self.assertEqual({name: (root / name).stat().st_mtime_ns for name in after}, modified)

    def test_manifest_rejects_invalid_metadata_and_dangling_owners(self):
        mutations = [
            lambda d: d.update(schema_version=1),
            lambda d: d['limits'][0]['checks'][0].pop('form'),
            lambda d: d['limits'][0]['checks'][0].pop('kind'),
            lambda d: d['limits'][0]['checks'][0].update(form='control'),
            lambda d: d['limits'].append(copy.deepcopy(d['limits'][0])),
            lambda d: d['limits'][0].update(value=True),
            lambda d: d['limits'][0].update(unit='characters'),
            lambda d: d['limits'][0].update(behavior=''),
            lambda d: d['limits'][0].update(checks=[]),
            lambda d: d['limits'][0]['sources'][0].update(path='missing.c'),
            lambda d: d['limits'][0]['sources'][0].update(symbol='missing_symbol_xyz'),
            lambda d: d['limits'][0]['checks'][0].update(path='missing_test.py'),
            lambda d: d['limits'][0].pop('route'),
            lambda d: d['limits'][0].update(route='guide'),
            lambda d: d['limits'][0].update(route='help'),
            lambda d: next(row for row in d['limits'] if row['id'] == 'attempt_target').update(route='inventory'),
        ]
        for mutate in mutations:
            data = copy.deepcopy(self.manifest)
            mutate(data)
            with self.assertRaises(ValueError):
                self.load(data)
        with self.assertRaises(ValueError):
            json.loads('{"value":1,"value":2}', object_pairs_hook=generator.unique_object)

    def test_rendering_preserves_handwritten_explanations(self):
        limits = self.load(self.manifest)
        before = ('handwritten introduction\n' + generator.START + '\n' + generator.END
                  + '\n' + generator.COVERAGE_START + '\n' + generator.COVERAGE_END
                  + '\nhandwritten end\n')
        rendered = generator.update_document(before, limits)
        self.assertTrue(rendered.startswith('handwritten introduction\n'))
        self.assertTrue(rendered.endswith('\nhandwritten end\n'))

    def test_staging_matches_the_signed_receipt_before_replacing_outputs(self):
        import build_contract
        import publication
        contract = build_contract.identity(ROOT)
        receipt = publication.record(ROOT, contract)
        with tempfile.TemporaryDirectory(prefix='pw-guide-stage-') as temporary:
            directory = Path(temporary)
            guide = directory / 'PolicyWitness.md'
            staged = directory / 'publication.json'
            signed = directory / 'signed.json'
            args = ('--stage-development', str(staged), '--build-contract', contract, '--signed-receipt', str(signed))
            guide.write_bytes(b'previous guide')
            staged.write_bytes(b'previous receipt')
            changed = copy.deepcopy(receipt)
            changed['guide']['sha256'] = '0' * 64
            publication.write(signed, changed)
            refused = self.command(ROOT, *args)
            self.assertNotEqual(refused.returncode, 0)
            self.assertIn('differs from the signed publication receipt', refused.stderr)
            self.assertEqual(guide.read_bytes(), b'previous guide')
            self.assertEqual(staged.read_bytes(), b'previous receipt')
            publication.write(signed, receipt)
            passed = self.command(ROOT, *args)
            self.assertEqual(passed.returncode, 0, passed.stderr)
            self.assertEqual(staged.read_bytes(), signed.read_bytes())
            self.assertEqual(guide.read_bytes(), (ROOT / publication.GUIDE).read_bytes())


class DevelopmentPublicationTests(receipts.TestCase):
    def test_signed_boundary_requires_exact_identity_and_complete_evidence(self):
        import hashlib
        import publication
        expected = publication.record(ROOT, 'development:control')
        self.assertEqual(expected['guide']['sha256'], hashlib.sha256((ROOT / publication.GUIDE).read_bytes()).hexdigest())
        self.assertEqual(publication.validate(expected, 'development:control'), expected)
        for change in (lambda x: x.pop('guide'), lambda x: x.update(status='current'),
                       lambda x: x['guide'].update(sha256='invalid'),
                       lambda x: x.update(build_contract='development:other')):
            value = copy.deepcopy(expected)
            change(value)
            with self.assertRaisesRegex(ValueError, 'inconsistent publication boundary'):
                publication.validate(value, 'development:control')


if __name__ == '__main__':
    sys.exit(receipts.timed_main(sys.modules[__name__], 'source_drift/limits_documentation', 'limits'))
