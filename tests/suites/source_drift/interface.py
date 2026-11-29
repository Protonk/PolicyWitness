"""Interface inventory, its joins, the residue baseline, the contract join and the literal rule: refusal controls."""
import copy
import importlib.util
import json
import sys
import tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tests/lib'))
sys.path.insert(0, str(ROOT / 'docs'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import receipts
import fixture_inputs
import check
import interface_literals


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


generator = module('generate_interface', ROOT / 'docs/generate_interface.py')
contract = module('generate_contract_stamps_for_interface', ROOT / 'docs/generate_contract_stamps.py')


class InterfaceInventoryTests(receipts.TestCase):
    def setUp(self):
        self.inventory = json.loads((ROOT / generator.INVENTORY).read_text())

    def fixture(self):
        directory = tempfile.TemporaryDirectory(prefix='pw-interface-')
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        fixture_inputs.copy_declared(ROOT, root, fixture_inputs.generator_inputs(ROOT, 'interface'))
        self.track_inputs(root)
        return root

    def command(self, root, *args):
        if root == ROOT:
            self.track_inputs(root, fixture_inputs.generator_inputs(root, 'interface'))
        return self.run_command([sys.executable, '-B', '-S', str(root / generator.GENERATOR_NAME), *args],
                                cwd=root, capture_output=True, text=True, timeout=60)

    def with_inventory(self, mutate):
        root = self.fixture()
        data = copy.deepcopy(self.inventory)
        mutate(data)
        (root / generator.INVENTORY).write_text(json.dumps(data, indent=2) + '\n')
        return root

    def entry(self, data, identifier):
        return next(entry for entry in data['entries'] if entry['id'] == identifier)

    def refused(self, root, expected, *args):
        """Both modes refuse with `expected` and change nothing."""
        before = fixture_inputs.snapshot(root)
        for mode in (('--check',), ()):
            result = self.command(root, *mode, *args)
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertIn(expected, result.stderr)
            self.assertEqual(fixture_inputs.snapshot(root), before, 'a refusal changed the checkout')

    def test_guide_reference_requires_one_published_heading(self):
        for replacement, diagnostic in [('## Other wait', 'missing timing section'),
                                        ('## Which wait ended?\n\n## Which wait ended?', '2 sections titled')]:
            with self.subTest(replacement=replacement):
                root = self.fixture()
                guide = root / 'docs/PolicyWitness.md'
                guide.write_text(guide.read_text().replace('## Which wait ended?', replacement))
                self.refused(root, diagnostic)

    def test_current_copies(self):
        result = self.command(ROOT, '--check')
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_field_declarations_refuse_ambiguous_keys_and_unreadable_statements(self):
        root = self.fixture()
        manifest = root / generator.request_fields.LIMITS
        data = json.loads(manifest.read_text())
        data['admission_fields']['extensionTarget']['key_components'] = 1
        manifest.write_text(json.dumps(data))
        self.refused(root, 'ambiguous help key')

        data['admission_fields']['extensionTarget']['key_components'] = 2
        data['admission_fields']['target']['aliases'].append('step_id')
        manifest.write_text(json.dumps(data))
        self.refused(root, 'a help alias repeats an admission field or help key')

        data['admission_fields']['target']['aliases'].pop()
        data['admission_fields']['stepId']['aliases'] = ['probe_plan.{step}.step_id']
        manifest.write_text(json.dumps(data))
        self.refused(root, 'stepId: unexpected or missing field registration')

        del data['admission_fields']['stepId']['aliases']
        data['admission_fields']['extensionDelivery']['statement'] = 'missing.field'
        manifest.write_text(json.dumps(data))
        self.refused(root, 'missing.field')

    def test_stale_refusal_and_no_check_writes(self):
        root = self.fixture()
        joins = root / generator.JOINS
        data = json.loads(joins.read_text())
        data['entries_no_case_reaches'].append('stale.control')
        joins.write_text(json.dumps(data, indent=2, sort_keys=True) + '\n')
        before = fixture_inputs.snapshot(root)
        result = self.command(root, '--check')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('stale: ' + generator.JOINS, result.stderr)
        self.assertEqual(fixture_inputs.snapshot(root), before)
        self.assertEqual(self.command(root).returncode, 0)
        self.assertEqual(self.command(root, '--check').returncode, 0)

    def test_inventory_refusals(self):
        def token(data):
            data['cards']['run']['text'] = data['cards']['run']['text'].replace('byoxpc', 'private')

        def label(data):
            data['cards']['example']['text'] = data['cards']['example']['text'].replace('sandbox_check', 'query')

        def shown(data):
            data['cards']['example']['text'] = data['cards']['example']['text'].replace('consume Alice', 'consume Carol')

        def reference(data):
            data['cards']['base']['references'].append('topic.absent')

        def duplicate(data):
            data['entries'].append(copy.deepcopy(data['entries'][0]))

        def kind(data):
            self.entry(data, 'tail.example')['kind'] = 'tolerates'

        def base(data):
            data['cards']['base']['text'] = 'run\nexample\n'

        def function(data):
            fact = next(f for f in data['result']['derived']['output_functions']
                        if f['of'] == 'normalized_outcome' and f['output'] == 'exit_code')
            fact['is_a_function'] = True

        def shared(data):
            data['result']['derived']['rows_sharing_outputs'].pop()

        def cards(data):
            self.entry(data, 'run.option.timeout_ms')['cards'] = []

        def newline(data):
            data['cards']['result']['text'] += '\n'

        for mutate, expected in ((token, "card run: token 'private' comes from no referenced entry"),
                                 (label, "card example: token 'query' comes from no referenced entry"),
                                 (shown, "card example: token 'Carol' comes from no referenced entry"),
                                 (reference, 'card base: references no entry: topic.absent'),
                                 (duplicate, 'duplicate identifier command.help'),
                                 (kind, "tail.example: unknown admission kind 'tolerates'"),
                                 (base, 'the base card does not list exactly the topic addresses'),
                                 (function, 'exit_code as a function of normalized_outcome is recorded as True; the rows give False'),
                                 (shared, 'rows sharing outputs are recorded as'),
                                 (cards, 'run.option.timeout_ms: its cards disagree with the cards that reference it'),
                                 (newline, 'card result: must end with exactly one newline')):
            with self.subTest(refusal=expected):
                self.refused(self.with_inventory(mutate), expected)

    def test_derived_result_facts_are_complete_and_witnessed(self):
        def missing_function(data):
            data['result']['derived']['output_functions'].pop()

        def duplicate_function(data):
            functions = data['result']['derived']['output_functions']
            functions.append(copy.deepcopy(functions[0]))

        def false_function(data):
            return next(fact for fact in data['result']['derived']['output_functions']
                        if not fact['is_a_function'])

        def missing_counterexample(data):
            false_function(data)['counterexample'] = None

        def uninformative_counterexample(data):
            fact = false_function(data)
            fact['counterexample'][1] = copy.deepcopy(fact['counterexample'][0])

        def false_counterexample(data):
            fact = next(fact for fact in data['result']['derived']['output_functions']
                        if fact['is_a_function'])
            fact['counterexample'] = copy.deepcopy(false_function(data)['counterexample'])

        def wrong_shared_output(data):
            data['result']['derived']['rows_sharing_outputs'][0]['shared_outputs'] = ['finished', True, 0]

        def missing_shared_output(data):
            del data['result']['derived']['rows_sharing_outputs'][0]['shared_outputs']

        for mutate, expected in (
                (missing_function, 'output functions must cover every ordered pair'),
                (duplicate_function, 'output functions must cover every ordered pair'),
                (missing_counterexample, 'needs a reachable counterexample'),
                (uninformative_counterexample, 'needs a reachable counterexample'),
                (false_counterexample, 'must have no counterexample'),
                (wrong_shared_output, 'are not reachable from both rows'),
                (missing_shared_output, 'are not reachable from both rows')):
            with self.subTest(mutation=mutate.__name__):
                self.refused(self.with_inventory(mutate), expected)

    def test_residue_accepts_reductions_and_refuses_new_members(self):
        # A member that moves between classes leaves every total unchanged and is still an addition.
        def moved(data):
            self.entry(data, 'tail.version')['kind'] = 'discards'
        root = self.with_inventory(moved)
        self.refused(root, 'new residue members need --refresh-residue and a reviewed diff:\n  /non_admits/discards/pub fn run: tail.version')
        result = self.command(root, '--refresh-residue')
        self.assertEqual(result.returncode, 0, result.stderr)
        classes = json.loads((root / generator.RESIDUE).read_text())['classes']['non_admits']
        self.assertIn('tail.version', classes['discards']['pub fn run']['members'])
        self.assertNotIn('tail.version', classes['refuses_always']['pub fn run']['members'])
        self.assertEqual(self.command(root, '--check').returncode, 0)

        # A document member that no card shows is an addition to its own class.
        def unshown(data):
            data['examples'][1]['omitted'].append('phases[].after_termination.actor_id')
        root = self.with_inventory(unshown)
        self.refused(root, 'new residue members need --refresh-residue and a reviewed diff:\n'
                           '  /example_members_no_card_shows: example.document.extension:phases[].after_termination.actor_id')

        # A removed member is a reduction; write mode records it without the refresh flag.
        # The member chosen is named by no retained mutation, which would otherwise be refused first.
        def reduced(data):
            data['entries'] = [entry for entry in data['entries'] if entry['id'] != 'runner_kind.machme@registry']
        root = self.with_inventory(reduced)
        self.assertNotEqual(self.command(root, '--check').returncode, 0)
        result = self.command(root)
        self.assertEqual(result.returncode, 0, result.stderr)
        residue = json.loads((root / generator.RESIDUE).read_text())
        self.assertEqual(residue['classes']['non_admits']['alias']['registry'],
                         {'count': 1, 'members': ['runner_kind.debuggable@registry']})
        self.assertNotIn('runner_kind.machme@registry', residue['identifiers'])

    def test_expanded_enumeration_is_recorded_through_the_refresh(self):
        # The committed baseline already records one expansion; this one replaces the read form's tail.
        recorded = json.loads((ROOT / generator.RESIDUE).read_text())['expansions']
        self.assertEqual([item['replaced'] for item in recorded], ['tail.test_input', 'tail.runner'])
        self.assertEqual(recorded[0]['exposed'], ['tail.test_input.read', 'test_input.form.read', 'test_input.unknown_form'])
        self.assertIn('runner.selector.id', recorded[1]['exposed'])

        def expand(data):
            data['entries'] = [entry for entry in data['entries'] if entry['id'] != 'tail.test_input.read']
            self.entry(data, 'test_input.form.read')['relationships']['tail'] = 'read_arguments'
            template = self.entry(data, 'run.option.timeout_ms')
            for identifier, spelling in (('test_input.read.shape', None), ('test_input.read.option.target', '--target')):
                data['entries'].append({**copy.deepcopy(template), 'id': identifier,
                                        'spellings': [spelling] if spelling else [], 'cards': []})
        root = self.with_inventory(expand)
        self.refused(root, 'new residue members need --refresh-residue')
        before = fixture_inputs.snapshot(root)
        for entry, expected in (('tail.runner.install', 'names no unenumerated entry of the baseline'),
                                ('tail.example', 'names no unenumerated entry of the baseline')):
            result = self.command(root, '--refresh-residue', '--expand', entry)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(expected, result.stderr)
            self.assertEqual(fixture_inputs.snapshot(root), before)
        result = self.command(root, '--expand', 'tail.test_input.read')
        self.assertIn('--expand records an expansion during --refresh-residue', result.stderr)
        result = self.command(root, '--refresh-residue', '--expand', 'tail.test_input.read')
        self.assertEqual(result.returncode, 0, result.stderr)
        residue = json.loads((root / generator.RESIDUE).read_text())
        self.assertEqual(residue['expansions'], recorded + [{
            'replaced': 'tail.test_input.read', 'exposed': ['test_input.read.option.target', 'test_input.read.shape']}])
        self.assertNotIn('pub fn cmd_test_input', residue['classes']['non_admits'].get('unenumerated', {}))
        # The record persists across ordinary runs while an exposed entry remains.
        self.assertEqual(self.command(root).returncode, 0)
        self.assertEqual(json.loads((root / generator.RESIDUE).read_text())['expansions'], residue['expansions'])

    def test_case_association_is_derived_from_arguments_and_required_results(self):
        reached = lambda *arguments: generator.exercised(list(arguments), self.inventory)
        self.assertEqual(reached('help'), ['command.help'])
        self.assertEqual(reached('help', 'run', 'junk'), ['command.help', 'topic.run', 'tail.run.field'])
        for key in ('target', 'attempt.target', 'phases.0.actions.2.attempt.target', 'probe_plan.1.attempt.target'):
            self.assertEqual(reached('help', 'run', key),
                             ['command.help', 'topic.run', 'run.field_lookup', 'run.field.target'], key)
        self.assertEqual(reached('help', 'run', 'phases.0.actions.2.target'),
                         ['command.help', 'topic.run', 'tail.run.field'])
        self.assertEqual(reached('help', '--run'), ['command.help', 'tail.help'])
        self.assertEqual(reached('help', {'hex': 'fffe'}), ['command.help', 'tail.help'])
        self.assertEqual(reached({'hex': '68656c70'}, {'hex': '72756e'}), ['command.help', 'topic.run'])
        self.assertEqual(reached('run', '--runner-mode', 'byoxpc', '/r.json'),
                         ['command.run', 'run.option.runner_mode', 'runner_kind.byoxpc@run_option', 'run.request_path'])
        self.assertEqual(reached('run', '--runner-mode', 'machme'), ['command.run', 'run.option.runner_mode'])
        for value in ('0', '-1', ' 1', '1_0', '18446744073709551616', {'hex': 'ff'}):
            with self.subTest(timeout=value):
                self.assertEqual(reached('run', '--timeout-ms', value, '--runner-mode', 'byoxpc', '/r.json'),
                                 ['command.run', 'run.option.timeout_ms'])
        self.assertEqual(reached('run', '--timeout-ms'), ['command.run', 'run.option.timeout_ms'])
        self.assertEqual(reached('run', '--timeout-ms', '+1', '/r.json'),
                         ['command.run', 'run.option.timeout_ms', 'run.request_path'])
        self.assertEqual(reached('run', '--runner-mode', 'machme', '--timeout-ms', '5'),
                         ['command.run', 'run.option.runner_mode'])
        self.assertEqual(reached('run', '/first.json', '/second.json', '--runner-mode', 'byoxpc'),
                         ['command.run', 'run.request_path'])
        self.assertEqual(reached('run', {'hex': '2d2dff'}, '/r.json'),
                         ['command.run', 'run.unknown_flag'])
        self.assertEqual(reached('run', '/r.json', '--bogus', '--timeout-ms', '5'),
                         ['command.run', 'run.request_path', 'run.unknown_flag'])
        self.assertEqual(reached('run', '--timeout-ms', '5', '--', '/r.json'),
                         ['command.run', 'run.option.timeout_ms', 'run.terminator'])
        self.assertEqual(reached('version'), ['command.version'])
        self.assertEqual(reached('--version', 'x'), ['command.version_flag', 'tail.version_flag'])
        self.assertEqual(reached('runner', 'list'), ['command.runner', 'runner.form.list'])
        self.assertEqual(reached('runner', 'remove', '--id', '--service-name'),
                         ['command.runner', 'runner.form.remove', 'runner.selector.id'])
        self.assertEqual(reached('runner', 'status', '--bogus', '--id', 'x'),
                         ['command.runner', 'runner.form.status', 'tail.runner.status'])
        # A command with forms: the first argument selects one, and the form's own rule reads the rest.
        form = lambda name, *more: ['command.test_input', 'test_input.form.' + name, *more]
        for arguments in ((), ('future', 'run'), ('--run',), ('Run',), ({'hex': 'ff'},)):
            with self.subTest(no_form=arguments):
                self.assertEqual(reached('test-input', *arguments), ['command.test_input', 'test_input.unknown_form'])
        self.assertEqual(reached('test-input', 'read'), form('read', 'tail.test_input.read'))
        self.assertEqual(reached('test-input', 'read', '--target', '/x'), form('read', 'tail.test_input.read'))
        self.assertEqual(reached('test-input', 'run'), form('run'))
        timeout, path = 'run.control.worker_timeout_ms', 'run.control.validator_executable_path'
        self.assertEqual(reached('test-input', 'run', '--worker-timeout-ms', '5', '/r.json'), form('run', timeout, 'run.request_path'))
        for value in ('-9223372036854775808', '+7', '0', '60001', '9223372036854775807'):
            with self.subTest(integer=value):
                self.assertEqual(reached('test-input', 'run', '--worker-timeout-ms', value, '/r.json'),
                                 form('run', timeout, 'run.request_path'))
        for value in ('soon', '1.5', '1e3', ' 5', '', '-', '9223372036854775808', '-9223372036854775809', {'hex': 'ff'}):
            with self.subTest(not_an_integer=value):
                self.assertEqual(reached('test-input', 'run', '--worker-timeout-ms', value, '/r.json'), form('run', timeout))
        self.assertEqual(reached('test-input', 'run', '--validator-io-timeout-ms'), form('run', 'run.control.validator_io_timeout_ms'))
        self.assertEqual(reached('test-input', 'run', '--worker-timeout-ms', '5', '--worker-timeout-ms', '6', '/r.json'),
                         form('run', timeout))
        # A text control takes the next argument as written, flag-shaped or empty.
        for value in ('--worker-timeout-ms', '', 'relative'):
            with self.subTest(text=value):
                self.assertEqual(reached('test-input', 'run', '--validator-executable-path', value, '/r.json'),
                                 form('run', path, 'run.request_path'))
        self.assertEqual(reached('test-input', 'run', '--validator-executable-path', {'hex': '2fff'}, '/r.json'), form('run', path))
        self.assertEqual(reached('test-input', 'run', '--runner-mode', 'byoxpc', '--worker-timeout-ms', '5', '--timeout-ms', '5', '--bogus'),
                         form('run', 'run.option.runner_mode', 'runner_kind.byoxpc@run_option', timeout,
                              'run.option.timeout_ms', 'run.unknown_flag'))
        self.assertEqual(reached('test-input', 'run', '--worker-executable-path', '/x'), form('run', 'run.unknown_flag'))
        # Under `run` a control's spelling is an unknown flag.
        self.assertEqual(reached('run', '--worker-timeout-ms', '5', '/r.json'), ['command.run', 'run.unknown_flag'])
        self.assertEqual(reached('example'), ['command.example'])
        self.assertEqual(reached('example', 'extension'), ['command.example', 'example.name.extension'])
        for tail in [('future',), ('extension', ''), ({'hex': 'ff'},)]:
            self.assertEqual(reached('example', *tail), ['command.example', 'tail.example'])
        self.assertEqual(reached('bogus'), [])
        self.assertEqual(reached(), [])
        envelope = lambda outcome, ok, status: {'stdout_json': {'/kind': 'run', '/result/normalized_outcome': outcome,
                                                               '/result/ok': ok, '/result/exit_code': status}}
        rows = lambda *fields: generator.result_rows(envelope(*fields), self.inventory)
        self.assertEqual(rows('tool_error', False, 2), ['result.tool_failure'])
        self.assertEqual(rows('finished', True, 0), ['result.admitted_finished'])
        self.assertEqual(rows('xpc_timeout', False, 1), ['result.admission_refusal', 'result.admitted_other'])
        # Two rows select these fields; the association cannot be derived.
        self.assertEqual(rows('bad_request', False, 1), ['result.local_request_refusal', 'result.admitted_other'])
        self.assertEqual(rows('runner_failed', False, 1), ['result.admitted_other'])
        self.assertEqual(rows('finished', False, 1), [])
        self.assertEqual(rows('tool_error', 0, 2), [])
        self.assertEqual(rows('finished', True, False), [])
        self.assertEqual(rows(False, False, 1), [])
        self.assertEqual(generator.result_rows({'stdout_json': {'/kind': 'version', '/result/ok': True}}, self.inventory), [])
        request = json.dumps({'contract': '{contract}', 'runner': {'mode': 'standard'}})
        for arguments in (['run', '{scratch}/r.json'], ['run', '--timeout-ms', '0']):
            # Staging bytes cannot establish that request admission reached a reader.
            self.assertEqual(generator.content_entries({'args': arguments, 'status': 2,
                                                        'files': {'r.json': request}}, self.inventory), [])
        self.assertEqual(generator.content_entries({'args': ['example'], 'status': 0}, self.inventory), ['example.document'])
        self.assertEqual(generator.content_entries({'args': ['example', 'extension'], 'status': 0}, self.inventory),
                         ['example.document.extension'])
        self.assertEqual(generator.content_entries({'args': ['example', 'x'], 'status': 2}, self.inventory), [])

    def test_join_records_are_checked(self):
        root = self.fixture()
        record = json.loads((root / generator.MUTATIONS).read_text())
        for mutate, expected in (
                (lambda r: r['mutations'].append({'id': 'control', 'entry': 'run.option.absent', 'mutation': 'x',
                                                  'checks': {'card': 'changed', 'contract': 'unchanged', 'cases': 'failed'}}),
                 'mutation control: names no entry: run.option.absent'),
                (lambda r: r['mutations'].append({'id': 'control', 'entry': 'command.run', 'mutation': 'x',
                                                  'checks': {'card': 'changed', 'contract': 'passed', 'cases': 'failed'}}),
                 "mutation control: each of ('card', 'contract', 'cases') takes one of"),
                (lambda r: r['mutations'].append({'id': 'control', 'entry': 'command.run', 'mutation': 'x',
                                                  'checks': {'card': 'changed', 'cases': 'failed'}}),
                 "mutation control: each of ('card', 'contract', 'cases') takes one of"),
                (lambda r: r['declared_associations'].append({'case': 'help.base', 'entry': 'topic.absent', 'reason': 'x'}),
                 'declared association names no entry: topic.absent'),
                (lambda r: r['declared_associations'].append({'case': 'absent.case', 'entry': 'command.run', 'reason': 'x'}),
                 'declared association names no case: absent.case')):
            with self.subTest(refusal=expected):
                data = copy.deepcopy(record)
                mutate(data)
                (root / generator.MUTATIONS).write_text(json.dumps(data))
                self.refused(root, expected)
        (root / generator.MUTATIONS).write_text(json.dumps(record))
        self.assertEqual(self.command(root, '--check').returncode, 0)

    def test_unrun_checks_cannot_establish_that_only_cases_moved(self):
        root = self.fixture()
        record = json.loads((root / generator.MUTATIONS).read_text())
        mutation = record['mutations'][0]
        mutation['checks'] = {'card': 'not_run', 'contract': 'unchanged', 'cases': 'failed'}
        (root / generator.MUTATIONS).write_text(json.dumps(record))
        problems, report = generator.joins(root, self.inventory)
        self.assertEqual(problems, [])
        result = next(item for item in report['mutations'] if item['id'] == mutation['id'])
        self.assertEqual(result['not_run'], ['card'])
        self.assertFalse(result['only_cases_moved'])

    def test_contract_join_compares_structured_facts_and_reports_prose(self):
        tree = contract.contract_module('tree').load_tree(ROOT)
        join = contract.contract_module('interface_join')
        problems, report = join.join(tree, self.inventory)
        self.assertEqual(problems, [])
        compared = {item['node']: len(item['compared']) for item in report}
        self.assertEqual(compared, {'request.specimen.emit_example': 0, 'request.options.precedence': 0,
                                    'request.overrides.test_input_run': 0,
                                    'refusals.controller.consequence.request_refusal': 3,
                                    'refusals.controller.consequence.tool_failure': 3,
                                    'envelope.data.select.finished': 4, 'envelope.data.select.other': 5})
        # A node with nothing compared is reported with the prose that stands uncompared.
        for item in report:
            if not item['compared']:
                self.assertTrue(item['prose'], item['node'])
        self.assertEqual(next(item for item in report if item['node'] == 'request.options.precedence')['free'], ['free.effect'])
        finished = next(item for item in report if item['node'] == 'envelope.data.select.finished')
        self.assertIn('Client capture and host reply admission have succeeded.', finished['free_when'])
        self.assertIn('result.admitted_finished: input class "admitted" (no structured contract binding)',
                      finished['uncompared'])
        rows = lambda data: {row['id']: row for row in data['result']['rows']}

        def swap(data):
            first, second = rows(data)['result.admitted_finished'], rows(data)['result.admitted_other']
            first['order'], second['order'] = second['order'], first['order']

        for mutate, expected in (
                (lambda d: rows(d)['result.tool_failure']['outputs'].update(exit_code=3),
                 'set_value(envelope.result.exit_code, 2) disagrees with result.tool_failure, whose exit_code is 3'),
                (lambda d: rows(d)['result.admitted_finished']['outputs'].update(ok=False),
                 'set_value(envelope.result.ok, True) disagrees with result.admitted_finished, whose ok is false'),
                (lambda d: rows(d)['result.local_request_refusal']['outputs'].update(normalized_outcome={'fixed': 'refused'}),
                 "test envelope.result.normalized_outcome == 'bad_request' disagrees with result.local_request_refusal"),
                (lambda d: rows(d)['result.local_request_refusal']['outputs'].update(ok=True),
                 'set_value(envelope.result.ok, False) disagrees with result.local_request_refusal, whose ok is true'),
                (lambda d: rows(d)['result.admitted_finished']['inputs'].update(host_outcome={'is': 'bad_request'}),
                 "test envelope.data.runner_result.normalized_outcome == 'finished' disagrees with result.admitted_finished"),
                (lambda d: rows(d)['result.admitted_other']['inputs'].update(host_outcome='absent'),
                 'test True under a present host reply disagrees with result.admitted_other'),
                (lambda d: rows(d)['result.admitted_other']['outputs'].update(normalized_outcome={'fixed': 'failed'}),
                 'retains the host label, but result.admitted_other gives {"fixed": "failed"}'),
                (swap, "envelope.data.select: its first-match cases cite rows out of the relation's order"),
                (lambda d: d['result']['rows'].remove(rows(d)['result.tool_failure']),
                 'refusals.controller.consequence.tool_failure: interface names no inventory entry: result.tool_failure'),
                (lambda d: d['entries'].remove(self.entry(d, 'run.option.runner_mode')),
                 'request.options.precedence: interface names no inventory entry: run.option.runner_mode'),
                (lambda d: d['examples'][1]['source'].update(symbol='UNPRESENTED_DOCUMENT'),
                 'example.document.extension: 0 example nodes present the whole of UNPRESENTED_DOCUMENT'),
                (lambda d: d['examples'][1]['source'].update(symbol=d['examples'][0]['source']['symbol']),
                 'example.document.extension: shares its source EXAMPLE_DOCUMENT with another published example')):
            with self.subTest(disagreement=expected):
                data = copy.deepcopy(self.inventory)
                mutate(data)
                found, _ = join.join(tree, data)
                self.assertTrue(any(expected in problem for problem in found), found)

    def test_contract_join_requires_positive_host_presence_for_the_fallback(self):
        tree = contract.contract_module('tree').load_tree(ROOT)
        join = contract.contract_module('interface_join')
        other = next(node for node in tree.nodes if node.id == 'envelope.data.select.other')
        for condition, necessary in (
                ('present(envelope.data.runner_result)', True),
                ('True and present(envelope.data.runner_result)', True),
                ('not present(envelope.data.runner_result)', False),
                ('True or present(envelope.data.runner_result)', False)):
            with self.subTest(condition=condition):
                other.context['when'] = condition
                problems, report = join.join(tree, self.inventory)
                self.assertEqual(problems, [])
                item = next(item for item in report if item['node'] == other.id)
                self.assertEqual(any('test True under present(' in fact for fact in item['compared']), necessary)
                self.assertIn(f'{other.id}: applicability {condition}', item['uncompared'])

    def literal_fixture(self):
        directory = tempfile.TemporaryDirectory(prefix='pw-interface-literals-')
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        rule = next(rule for rule in check.RULES if rule.id == 'interface_literals')
        fixture_inputs.copy_declared(ROOT, root, fixture_inputs.expand(ROOT, rule.inputs, rule.helpers))
        self.track_inputs(root)
        return root

    def test_literal_rule_refuses_spellings_beside_the_tables(self):
        root = self.literal_fixture()
        self.assertEqual(interface_literals.findings(root, self.inventory), [])

        def edited(relative, old, new, expected):
            path = root / relative
            original = path.read_text()
            self.assertEqual(original.count(old), 1, (relative, old))
            path.write_text(original.replace(old, new))
            found = [message for _, _, message in interface_literals.findings(root, self.inventory)]
            path.write_text(original)
            self.assertTrue(found and all(expected in message for message in found), found)

        edited('controller/src/run_flow.rs', '        let arg = args[idx].to_string_lossy();\n',
               '        let arg = args[idx].to_string_lossy();\n        if arg == "--help" {\n            break;\n        }\n',
               'fn parse_arguments: compared with a literal: "--help"')
        for signature in ('fn parse_install_arguments(args: &[OsString]) -> Result<InstallArguments, String> {',
                          'fn cmd_runner_remove(args: &[OsString]) -> Result<i32, String> {'):
            edited('controller/src/runner_commands.rs', signature,
                   signature + '\n    if args[0] == "--unregistered" { unreachable!(); }',
                   'compared with a literal: "--unregistered"')
        edited('controller/src/cli.rs', 'pub fn run(argv: Vec<OsString>) -> i32 {\n',
               'pub fn run(argv: Vec<OsString>) -> i32 {\n    match argv.first().and_then(|first| first.to_str()) {\n'
               '        Some("-h") => return help::cmd_help(&[]),\n        _ => {}\n    }\n',
               'pub fn run: matched against a literal pattern: "-h"')
        edited('controller/src/help.rs', '    let topic = Topic::select(tail);\n',
               '    let topic = Topic::select(tail).filter(|_| !tail[0].to_string_lossy().starts_with("res"));\n',
               'pub fn cmd_help: starts_with on a literal: "res"')
        edited('controller/src/runner_select.rs', '    Reader::RequestSelector.resolve(value).ok_or_else(|| {\n',
               '    if matches!(value, "legacy") {\n        return Ok(RunnerKind::Byoxpc);\n    }\n'
               '    Reader::RequestSelector.resolve(value).ok_or_else(|| {\n',
               'fn parse_runner_mode: matched against a literal pattern: "legacy"')
        edited('controller/interface/cards.rs', '            out.line(1, option.def().spelling);\n',
               '            out.line(1, "--runner-mode");\n',
               'the card renderer spells a card element itself: "--runner-mode"')
        edited('controller/src/runner_commands.rs', '    Reader::InstallOption\n',
               '    let _hint = "use byoxpc, not machme";\n    Reader::InstallOption\n',
               'a literal spells a word the runner-kind table aliases: "use byoxpc, not machme"')
        edited('controller/src/test_input.rs', 'pub fn cmd_test_input(args: &[OsString]) -> i32 {\n',
               'pub fn cmd_test_input(args: &[OsString]) -> i32 {\n'
               '    if args.first().is_some_and(|first| first == "submit") {\n        return 2;\n    }\n',
               'pub fn cmd_test_input: compared with a literal: "submit"')
        edited('controller/src/run_flow.rs', 'fn parse_arguments(args: &[OsString], form: Form) -> Arguments {',
               'fn parse_argument_vector(args: &[OsString], form: Form) -> Arguments {',
               "cannot read the governed block 'fn parse_arguments'")
        # Character literals holding escapes are read as literals: compared in a
        # governed reader they are refused by name, and elsewhere they pass.
        edited('controller/src/run_flow.rs', '        let arg = args[idx].to_string_lossy();\n',
               "        let arg = args[idx].to_string_lossy();\n        if arg.starts_with('\\'') {\n            break;\n        }\n",
               "fn parse_arguments: starts_with on a literal: '\\''")
        for literal in ("b'\\''", "'\\\\'", "b'\\x7f'", "'\\u{27}'", "b'\\n'"):
            edited('controller/src/run_flow.rs', '        let arg = args[idx].to_string_lossy();\n',
                   '        let arg = args[idx].to_string_lossy();\n        if arg == ' + literal + ' {\n            break;\n        }\n',
                   'fn parse_arguments: compared with a literal: ' + literal)
        source = root / 'controller/src/run_flow.rs'
        original = source.read_text()
        governed = 'fn parse_arguments(args: &[OsString], form: Form) -> Arguments {'
        self.assertEqual(original.count(governed), 1)
        source.write_text(original.replace(governed,
            "const ESCAPED_FORMS: [u8; 4] = [b'\\'', b'\\\\', b'\\x7f', b'\\n'];\n"
            "const ESCAPED_CHARS: [char; 2] = ['\\'', '\\u{27}'];\n\n" + governed))
        self.assertEqual(interface_literals.findings(root, self.inventory), [])
        source.write_text(original)
        # A diagnostic, a field name passed as an argument and test code are not comparisons.
        self.assertEqual(interface_literals.findings(root, self.inventory), [])


if __name__ == '__main__':
    sys.exit(receipts.timed_main(sys.modules[__name__], 'source_drift/interface_inventory', 'interface'))
