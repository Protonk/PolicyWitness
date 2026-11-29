#!/usr/bin/env python3
"""Maintain the committed interface inventory, its joins and its residue baseline.

The controller's build script writes the inventory from the definitions the
binary compiles and stops a build whose committed copy is stale; that is the
freshness check for the inventory. This generator checks the committed copy
without Cargo, derives the case and mutation joins from retained data and
holds the residue baseline: write mode records reductions, and additions need
--refresh-residue and a reviewed diff. --refresh-inventory first replaces the
committed inventory from a build-script run.
"""
import argparse
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import markdown_reader
import request_fields
import publication

ROOT = Path(__file__).resolve().parents[1]
DIRECTORY = 'controller/interface'
INVENTORY = DIRECTORY + '/inventory.json'
RESIDUE = DIRECTORY + '/residue.json'
JOINS = DIRECTORY + '/joins.json'
MUTATIONS = DIRECTORY + '/mutations.json'
CASES = 'controller/integration/interface_cases.json'
GUIDE_EXPORT = DIRECTORY + '/guide_section.rs'
OUTPUTS = (GUIDE_EXPORT, INVENTORY, RESIDUE, JOINS, request_fields.SWIFT, request_fields.RUST)
GENERATOR_NAME = 'docs/generate_interface.py'
KINDS = ('admits', 'refuses_always', 'discards', 'alias', 'unenumerated')
CHECKS = ('card', 'contract', 'cases')
STATES = ('not_run', 'unchanged', 'changed', 'failed')
UNLISTED = {'unlisted': True}


def canonical(value):
    return json.dumps(value, indent=2, sort_keys=True, ensure_ascii=True) + '\n'


def read_json(root, name):
    return json.loads((root / name).read_text())


def input_paths(root):
    """Every path a default or check run reads."""
    return sorted({GENERATOR_NAME, *OUTPUTS, MUTATIONS, CASES, *request_fields.INPUTS, publication.GUIDE, 'docs/publication.py',
                   *markdown_reader.source_files(root)})


def built_inventory(root, exports):
    """The inventory a build-script run writes, from an isolated Cargo output directory."""
    target = os.environ.get('PW_INTERFACE_TARGET_DIR')
    with tempfile.TemporaryDirectory(prefix='pw-interface-') as scratch:
        package = root / 'controller'
        proposed = {name: exports[name] for name in (request_fields.RUST, GUIDE_EXPORT)}
        if any(not (root / name).is_file() or (root / name).read_text() != value for name, value in proposed.items()):
            # Build the proposed export before publishing it or any other output.
            package = Path(scratch) / 'controller'
            for name in ('src', 'interface', 'integration'):
                shutil.copytree(root / 'controller' / name, package / name)
            for name in ('Cargo.toml', 'Cargo.lock', 'build.rs'):
                shutil.copy(root / 'controller' / name, package / name)
            for name, value in proposed.items():
                (package / Path(name).relative_to('controller')).write_text(value)
        command = ['cargo', 'check', '--offline', '--manifest-path', str(package / 'Cargo.toml'),
                   '--target', 'aarch64-apple-darwin', '--target-dir', target or scratch,
                   '--message-format=json', '--bin', 'policy-witness']
        environment = {**os.environ, 'PW_INTERFACE_REFRESH': '1'}
        environment.pop('PW_BUILD_CONTRACT', None)
        result = subprocess.run(command, capture_output=True, text=True, env=environment)
        if result.returncode:
            raise ValueError('the controller build script did not run:\n' + result.stderr[-2000:])
        for line in result.stdout.splitlines():
            message = json.loads(line)
            if message.get('reason') == 'build-script-executed' and '/controller' in message.get('package_id', ''):
                return (Path(message['out_dir']) / 'interface/inventory.json').read_text()
    raise ValueError('Cargo reported no build-script run for the controller package')


def all_ids(inventory):
    ids = [entry['id'] for entry in inventory['entries']]
    ids += [row['id'] for row in inventory['result']['rows']]
    ids += [inventory['guide_section']['id'], inventory['removal']['id'], 'result.fields', *(doc['id'] for doc in inventory['examples'])]
    return ids


def card_tokens(inventory, name):
    """Every token the card's referenced entries, example fields and result rows can supply."""
    known = {entry['id']: entry for entry in inventory['entries']}
    examples = {doc['id']: doc for doc in inventory['examples']}
    rows = {row['id']: row for row in inventory['result']['rows']}
    supplied = set()
    for reference in inventory['cards'][name]['references']:
        if reference in known:
            definition = known[reference]
            supplied.update(definition['spellings'])
            for key in ('description', 'operand', 'default_label', 'range_label'):
                supplied.update(definition['relationships'].get(key, '').split())
        elif reference == inventory['removal']['id']:
            supplied.add(inventory['removal']['field'])
            for row in inventory['removal']['rows']:
                supplied.add(json.dumps(row['retained']))
                for line in row['guidance']:
                    supplied.update(line.split())
        elif reference in rows:
            if 'label_description' in rows[reference]:
                supplied.update(rows[reference]['label_description'].split())
                supplied.add('{doc_base}' + rows[reference]['destination'])
            outputs = rows[reference]['outputs']
            outcome = outputs['normalized_outcome']
            if isinstance(outcome, dict):
                supplied.update([outcome['fixed']] if 'fixed' in outcome else outcome['refusal'])
            host = rows[reference]['inputs']['host_outcome']
            if isinstance(host, dict):
                supplied.add(host['is'])
            supplied.update([json.dumps(outputs['ok']), json.dumps(outputs['exit_code'])])
        elif reference == inventory['guide_section']['id']:
            section = inventory['guide_section']
            supplied.update((section['file'] + ' — ' + section['heading']).split())
            supplied.add('{doc_base}' + section['destination'])
        elif reference == 'result.fields':
            supplied.update(field['name'] for field in inventory['result']['fields'])
        elif reference in examples:
            supplied.update(shown_tokens(examples[reference]['shown']))
    return supplied


def shown_tokens(value):
    """Every member name and scalar among an example's shown members."""
    if isinstance(value, dict):
        return set(value) | {token for member in value.values() for token in shown_tokens(member)}
    if isinstance(value, list):
        return {token for member in value for token in shown_tokens(member)}
    return {value}


def relation(inventory):
    """The result relation evaluated from its rows alone: (row id, outputs) over every input combination."""
    rows = sorted(inventory['result']['rows'], key=lambda row: row['order'])
    labels, refusals = [], []
    for row in rows:
        outcome, host = row['outputs']['normalized_outcome'], row['inputs']['host_outcome']
        if isinstance(outcome, dict) and 'fixed' in outcome:
            labels.append(outcome['fixed'])
        if isinstance(outcome, dict) and 'refusal' in outcome:
            refusals = outcome['refusal']
        if isinstance(host, dict):
            labels.append(host['is'])
    evaluated = []
    for name in dict.fromkeys(row['inputs']['class'] for row in rows):
        members = [row for row in rows if row['inputs']['class'] == name]
        reads_host = any(row['inputs']['host_outcome'] != 'unread' for row in members)
        hosts = [None, *dict.fromkeys(labels + refusals), UNLISTED] if reads_host else [None]
        for host in hosts:
            for refusal in (refusals if any(isinstance(row['outputs']['normalized_outcome'], dict)
                                            and 'refusal' in row['outputs']['normalized_outcome'] for row in members) else [None]):
                for row in members:
                    condition = row['inputs']['host_outcome']
                    holds = (condition == 'unread' or (condition == 'present' and host is not None)
                             or (condition == 'absent' and host is None)
                             or (isinstance(condition, dict) and host == condition['is']))
                    if not holds:
                        continue
                    outcome = row['outputs']['normalized_outcome']
                    label = (outcome['fixed'] if isinstance(outcome, dict) and 'fixed' in outcome
                             else refusal if isinstance(outcome, dict) else host)
                    evaluated.append((row['id'], [label, row['outputs']['ok'], row['outputs']['exit_code']]))
                    break
                else:
                    raise ValueError(f'the result relation has no row for class {name} with host label {host!r}')
    return evaluated


def validate(inventory):
    """Problems in the committed inventory that need no build to find."""
    problems = []
    ids = all_ids(inventory)
    problems += [f'duplicate identifier {name}' for name in sorted({name for name in ids if ids.count(name) > 1})]
    for entry in inventory['entries']:
        if entry['kind'] not in KINDS:
            problems.append(f'{entry["id"]}: unknown admission kind {entry["kind"]!r}')
    referenced = {}
    for name, card in inventory['cards'].items():
        text = card['text']
        if not text.endswith('\n') or text.endswith('\n\n') or not text.strip():
            problems.append(f'card {name}: must end with exactly one newline')
        for reference in card['references']:
            if reference not in ids:
                problems.append(f'card {name}: references no entry: {reference}')
            referenced.setdefault(reference, []).append(name)
        supplied = card_tokens(inventory, name)
        for token in text.split():
            if token not in supplied:
                problems.append(f'card {name}: token {token!r} comes from no referenced entry')
    for record in [*inventory['entries'], *inventory['result']['rows'], *inventory['examples'], inventory['removal'], inventory['guide_section'],
                   {'id': 'result.fields', 'cards': inventory['result']['cards']}]:
        if sorted(record['cards']) != sorted(set(referenced.get(record['id'], []))):
            problems.append(f'{record["id"]}: its cards disagree with the cards that reference it')
    base = inventory['cards'].get('base', {}).get('text', '').split()
    topics = [entry['spellings'][0] for entry in inventory['entries'] if entry['id'].startswith('topic.')]
    if base != topics:
        problems.append('the base card does not list exactly the topic addresses, in order')
    problems += [f'topic address {address!r} is flag-shaped' for address in topics if address.startswith('-')]
    # Recompute output dependencies and shared outputs from the rows. Inputs
    # absent from the row predicates are evaluated by the build script instead.
    try:
        evaluated = relation(inventory)
    except ValueError as error:
        return problems + [str(error)]
    derived, names = inventory['result']['derived'], [field['name'] for field in inventory['result']['fields']]
    if derived['outputs'] != names:
        problems.append('result: derived outputs are not the result fields')
    tuples = [outputs for _, outputs in evaluated]
    reachable = {canonical(outputs) for outputs in tuples}
    expected_pairs = {(source, target) for source in names for target in names if source != target}
    recorded_pairs = [(fact['of'], fact['output']) for fact in derived['output_functions']]
    if set(recorded_pairs) != expected_pairs or len(recorded_pairs) != len(expected_pairs):
        problems.append('result: output functions must cover every ordered pair of distinct result fields exactly once')
    for fact in derived['output_functions']:
        if (fact['of'], fact['output']) not in expected_pairs:
            continue
        source, target = names.index(fact['of']), names.index(fact['output'])
        function = not any(canonical(first[source]) == canonical(second[source])
                           and canonical(first[target]) != canonical(second[target])
                           for first in tuples for second in tuples)
        if type(fact['is_a_function']) is not bool or function != fact['is_a_function']:
            problems.append(f'result: {fact["output"]} as a function of {fact["of"]} is recorded as {fact["is_a_function"]}; the rows give {function}')
        witness = fact.get('counterexample')
        if function:
            if witness is not None:
                problems.append(f'result: {fact["output"]} as a function of {fact["of"]} must have no counterexample')
        elif (not isinstance(witness, list) or len(witness) != 2
              or any(canonical(item) not in reachable for item in witness)
              or canonical(witness[0][source]) != canonical(witness[1][source])
              or canonical(witness[0][target]) == canonical(witness[1][target])):
            problems.append(f'result: {fact["output"]} as a function of {fact["of"]} needs a reachable counterexample with equal {fact["of"]} and different {fact["output"]}')
    row_outputs = {}
    for row, outputs in evaluated:
        row_outputs.setdefault(row, set()).add(canonical(outputs))
    shared = {tuple(sorted([first, second])): first_outputs & second_outputs
              for first, first_outputs in row_outputs.items()
              for second, second_outputs in row_outputs.items()
              if first < second and first_outputs & second_outputs}
    recorded = sorted(sorted(item['rows']) for item in derived['rows_sharing_outputs'])
    expected = sorted(list(pair) for pair in shared)
    if expected != recorded:
        problems.append(f'result: rows sharing outputs are recorded as {recorded}; the rows give {expected}')
    for fact in derived['rows_sharing_outputs']:
        pair = tuple(sorted(fact['rows']))
        if canonical(fact.get('shared_outputs')) not in shared.get(pair, set()):
            problems.append(f'result: shared outputs for {list(pair)} are not reachable from both rows')
    return problems


def matches_field(pattern, key):
    pieces = key.split('.')
    for i, part in enumerate(pattern.split('.')):
        if i >= len(pieces):
            return False
        if part == '{role}':
            return True
        if part.startswith('{'):
            if not re.fullmatch(r'0|[1-9][0-9]{0,18}', pieces[i]) or int(pieces[i]) > 2**63 - 1:
                return False
        elif part != pieces[i]:
            return False
    return len(pieces) == len(pattern.split('.'))


def argument_text(argument, errors='strict'):
    """Decode the corpus's byte arguments with the reader's UTF-8 policy."""
    if isinstance(argument, str):
        return argument
    try:
        return bytes.fromhex(argument['hex']).decode('utf-8', errors=errors)
    except UnicodeDecodeError:
        return None


def admits_milliseconds(value, minimum=0):
    """The u64 decimal syntax shared by both command-line timeout operands."""
    if not isinstance(value, str) or not re.fullmatch(r'\+?[0-9]+', value):
        return False
    digits = value.lstrip('+0') or '0'
    return len(digits) <= 20 and minimum <= int(digits) < 2**64


def run_arguments(tail, entries, form=None):
    """The entries `run`'s argument rule reaches in `tail`; `form` names the form whose controls are admitted too."""
    options = {entry['spellings'][0]: entry for entry in entries.values() if entry['id'].startswith('run.option.')}
    controls = {entry['spellings'][0]: entry for entry in entries.values()
                if entry['id'].startswith('run.control.') and entry['relationships']['form'] == form}
    prefix = entries['run.unknown_flag']['relationships']['flag_prefix']
    terminator = entries['run.terminator']['spellings'][0]
    reached, seen = [], set()
    index = 0
    has_path = False
    while index < len(tail):
        argument = argument_text(tail[index], errors='replace')
        if argument == terminator:
            reached.append('run.terminator')
            break
        if not argument.startswith(prefix):
            reached.append('run.request_path')
            if has_path:
                break
            has_path = True
            index += 1
            continue
        value = argument_text(tail[index + 1]) if index + 1 < len(tail) else None
        if argument in controls:
            reached.append(controls[argument]['id'])
            rule = controls[argument]['relationships']['value']
            if argument in seen or not isinstance(value, str):
                break
            seen.add(argument)
            if 'integer' in rule:
                # Rust's i64 parser accepts ASCII decimal digits and one optional sign.
                if (rule['integer'] != 'i64' or not re.fullmatch(r'[+-]?[0-9]+', value)
                        or len(value.lstrip('+-0')) > 19 or not -2**63 <= int(value) <= 2**63 - 1):
                    break
            elif 'text' not in rule:
                raise ValueError(f'no case derivation for control value rule: {rule}')
            index += 2
            continue
        if argument not in options:
            reached.append('run.unknown_flag')
            break
        reached.append(options[argument]['id'])
        rule = options[argument]['relationships']['value']
        reader = rule.get('runner_kind_reader')
        word = next((entry for entry in entries.values() if reader and isinstance(value, str)
                     and entry['id'].startswith('runner_kind.') and entry['id'].endswith('@' + reader)
                     and entry['spellings'] == [value]), None)
        if word:
            reached.append(word['id'])
        if reader:
            if not word or word['kind'] not in ('admits', 'alias'):
                break
        elif 'milliseconds' in rule:
            if not admits_milliseconds(value, rule['milliseconds']['min']):
                break
        else:
            raise ValueError(f'no case derivation for option value rule: {rule}')
        index += 2
    return reached


def exercised(arguments, inventory):
    """The entries one argument vector reaches, derived from the spellings and rules the inventory records."""
    entries = {entry['id']: entry for entry in inventory['entries']}
    commands = {entry['spellings'][0]: entry for entry in entries.values() if entry['id'].startswith('command.')}
    first = argument_text(arguments[0]) if arguments else None
    if first not in commands:
        return []
    command = commands[first]
    reached, tail = [command['id']], arguments[1:]
    name = command['id'].split('.', 1)[1]
    rule = command['relationships']['tail']
    if rule == 'topic':
        topics = {entry['spellings'][0]: entry['id'] for entry in entries.values() if entry['id'].startswith('topic.')}
        topic = argument_text(tail[0]) if tail else None
        if topic in topics:
            reached.append(topics[topic])
            tail = tail[1:]
        if topic in topics and topics[topic] == entries['tail.' + name]['relationships'].get('lookup_topic') and tail:
            key = argument_text(tail[0]) if len(tail) == 1 else None
            for entry in entries.values():
                if not entry['id'].startswith('run.field.') or key is None:
                    continue
                patterns = [entry['relationships']['pattern'], *entry['relationships']['aliases']]
                if key in entry['spellings'] or any(matches_field(pattern, key) for pattern in patterns):
                    reached += [e['id'] for e in entries.values() if e['relationships'].get('operand')
                                and e['relationships'].get('topic') == topics[topic]]
                    reached.append(entry['id'])
                    break
            else:
                patterns = entries['run.field_lookup']['relationships']['inventory_fields']
                reached.append('run.field_lookup' if key is not None and any(
                    matches_field(pattern, key) for pattern in patterns) else 'tail.run.field')
        elif tail:
            reached.append('tail.' + name)
    elif rule == 'run_arguments':
        reached += run_arguments(tail, entries)
    elif rule == 'example_name' and tail:
        word = argument_text(tail[0])
        named = next((entry for entry in entries.values() if entry['id'].startswith('example.name.')
                      and entry['spellings'] == [word]), None)
        reached.append(named['id'] if named and len(tail) == 1 else 'tail.' + name)
    elif rule == 'runner_form':
        forms = {entry['spellings'][0]: entry for entry in entries.values() if entry['id'].startswith('runner.form.')}
        form = forms.get(argument_text(tail[0]) if tail else None)
        if form is None:
            reached.append('runner.unknown_form')
        else:
            reached.append(form['id'])
            rest = tail[1:]
            selectors = {entry['spellings'][0]: entry for entry in entries.values()
                         if entry['id'].startswith('runner.selector.') and form['relationships']['takes_selector']}
            options = {entry['spellings'][0]: entry for entry in entries.values()
                       if '.option.' in entry['id'] and entry['relationships'].get('form') == form['id']}
            choices = selectors | options
            selected = False
            while rest and (option := choices.get(argument_text(rest[0]))):
                reached.append(option['id'])
                if option in selectors.values():
                    if selected:
                        break
                    selected = True
                if option['id'] == 'runner.install.option.kind':
                    value = argument_text(rest[1]) if len(rest) > 1 else None
                    word = next((entry for entry in entries.values() if entry['id'].endswith('@install_option')
                                 and entry['spellings'] == [value]), None)
                    if word:
                        reached.append(word['id'])
                    if value != option['relationships']['operand']:
                        rest = []
                        break
                if option['id'] == 'runner.verify.option.timeout_ms' and not admits_milliseconds(
                        argument_text(rest[1]) if len(rest) > 1 else None):
                    rest = []
                    break
                rest = rest[2:] if option['relationships'].get('operand') else rest[1:]
            if rest:
                reached.append('tail.runner.' + form['id'].rsplit('.', 1)[1])
    elif rule == 'form':
        forms = {entry['spellings'][0]: entry for entry in entries.values() if entry['id'].startswith(name + '.form.')}
        form = forms.get(argument_text(tail[0]) if tail else None)
        if form is None:
            reached.append(name + '.unknown_form')
        else:
            reached.append(form['id'])
            if form['relationships']['tail'] == 'run_arguments':
                reached += run_arguments(tail[1:], entries, form['id'])
            elif form['relationships']['tail'] == 'unenumerated' or tail[1:]:
                reached.append(f'tail.{name}.' + form['id'].rsplit('.', 1)[1])
    elif rule == 'unenumerated' or tail:
        reached.append('tail.' + name)
    return list(dict.fromkeys(reached))


def content_entries(step, inventory):
    """A successful publisher establishes its document; staged files establish no reader reach."""
    reached = exercised(step['args'], inventory)
    if 'command.example' not in reached or step.get('status') != 0 or 'tail.example' in reached:
        return []
    if len(step['args']) == 1:
        return [doc['id'] for doc in inventory['examples'] if doc['name'] is None]
    return [entry['relationships']['document'] for entry in inventory['entries']
            if entry['id'] in reached and 'document' in entry['relationships']]


def result_rows(expected, inventory):
    """The result rows whose outputs equal a case's required result fields."""
    names = [field['name'] for field in inventory['result']['fields']]
    required = expected.get('stdout_json') or {}
    if expected.get('stdout_json', {}).get('/kind') != 'run' or any('/result/' + name not in required for name in names):
        return []
    wanted = [required['/result/' + name] for name in names]
    evaluated = relation(inventory)
    listed = {outputs[0] for _, outputs in evaluated if isinstance(outputs[0], str)}
    # A label the relation spells nowhere can only be a retained host label.
    return list(dict.fromkeys(row for row, outputs in evaluated
                              if canonical(outputs) == canonical(wanted)
                              or (outputs[0] == UNLISTED and isinstance(wanted[0], str)
                                  and wanted[0] not in listed
                                  and canonical(outputs[1:]) == canonical(wanted[1:]))))


def joins(root, inventory):
    cases = read_json(root, CASES)['cases'] if (root / CASES).exists() else []
    mutations = read_json(root, MUTATIONS) if (root / MUTATIONS).exists() else {'mutations': [], 'declared_associations': []}
    ids = all_ids(inventory)
    problems, by_case = [], {}
    declared = {}
    for item in mutations.get('declared_associations', []):
        if item['entry'] not in ids:
            problems.append(f'declared association names no entry: {item["entry"]}')
        declared.setdefault(item['case'], []).append(item['entry'])
    for case in cases:
        steps = case.get('steps') or [case]
        reached, ambiguous = [], []
        for step in steps:
            reached += exercised(step['args'], inventory) + content_entries(step, inventory)
            rows = result_rows(step, inventory)
            if len(rows) == 1:
                reached += rows + ['result.fields']
            elif rows:
                ambiguous.append(rows)
        reached += declared.get(case['id'], [])
        by_case[case['id']] = {
            'entries': list(dict.fromkeys(reached)),
            'ambiguous_rows': ambiguous,
            'declared': declared.get(case['id'], []),
            'test_owned_inputs': any(step.get('files') or step.get('env') for step in steps),
        }
    for case in declared:
        if case not in by_case:
            problems.append(f'declared association names no case: {case}')
    reaching = {name: [case for case, value in by_case.items() if name in value['entries']] for name in ids}
    table = []
    for mutation in mutations.get('mutations', []):
        if mutation['entry'] not in ids:
            problems.append(f'mutation {mutation["id"]}: names no entry: {mutation["entry"]}')
        states = mutation['checks']
        if set(states) != set(CHECKS) or any(state not in STATES for state in states.values()):
            problems.append(f'mutation {mutation["id"]}: each of {CHECKS} takes one of {STATES}')
            continue
        moved = [name for name in CHECKS if states[name] in ('changed', 'failed')]
        table.append({'id': mutation['id'], 'entry': mutation['entry'], **states,
                      'not_run': [name for name in CHECKS if states[name] == 'not_run'],
                      'only_cases_moved': moved == ['cases'] and all(state != 'not_run' for state in states.values())})
    report = {
        'cases': by_case,
        'entries_no_case_reaches': sorted(name for name, found in reaching.items() if not found),
        'entries_reached_only_with_test_owned_inputs': sorted(
            name for name, found in reaching.items() if found and all(by_case[case]['test_owned_inputs'] for case in found)),
        'mutations': table,
        'entries_no_mutation_names': sorted(set(ids) - {item['entry'] for item in table}),
    }
    return problems, report


def residue(inventory, report, expansions):
    """The residue classes, each as member identifiers with their count, and the recorded expansions."""
    def members(names):
        names = sorted(names)
        return {'count': len(names), 'members': names}
    non_admits = {}
    for entry in inventory['entries']:
        if entry['kind'] != 'admits':
            reader = entry['reader'].get('reader') or entry['reader']['symbol']
            non_admits.setdefault(entry['kind'], {}).setdefault(reader, []).append(entry['id'])
    uncarded = [record['id'] for record in [*inventory['entries'], *inventory['result']['rows'], *inventory['examples'], inventory['removal']]
                if not record['cards']]
    exceptions = [f'{name}:{item["role"]}:{item["token"]}' for name, card in inventory['cards'].items()
                  for item in card.get('token_exceptions', [])]
    omitted = [f'{doc["id"]}:{path}' for doc in inventory['examples'] for path in doc['omitted']]
    return {
        'classes': {
            'non_admits': {kind: {reader: members(names) for reader, names in sorted(readers.items())}
                           for kind, readers in sorted(non_admits.items())},
            'referenced_by_no_card': members(uncarded),
            'reached_only_with_test_owned_inputs': members(report['entries_reached_only_with_test_owned_inputs']),
            'token_exceptions': members(exceptions),
            'example_members_no_card_shows': members(omitted),
        },
        'expansions': expansions,
    }


def flat(value, prefix=''):
    """Every (class path, member) pair of the residue classes."""
    if 'members' in value and 'count' in value:
        return {(prefix, member) for member in value['members']}
    return {pair for key, child in value.items() for pair in flat(child, f'{prefix}/{key}')}


def expanded(baseline, inventory, replaced, added):
    """The expansion records after `replaced`, an unenumerated entry of the baseline, gave way to enumerated ones."""
    ids = all_ids(inventory)
    kept = [item for item in (baseline or {}).get('expansions', []) if any(name in ids for name in item['exposed'])]
    if replaced is None:
        return kept
    opaque = {member for path, member in flat((baseline or {}).get('classes', {})) if path.startswith('/non_admits/unenumerated/')}
    if replaced not in opaque:
        raise ValueError(f'--expand names no unenumerated entry of the baseline: {replaced}')
    if replaced in ids:
        raise ValueError(f'--expand: {replaced} is still an inventory entry; expansion replaces it')
    exposed = sorted({member for _, member in added} | (set(ids) - set(baseline.get('identifiers', ids))))
    if not exposed:
        raise ValueError(f'--expand: no entry is new beside the removal of {replaced}')
    return kept + [{'replaced': replaced, 'exposed': exposed}]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='write nothing; refuse a stale or inconsistent committed copy')
    parser.add_argument('--refresh-inventory', action='store_true',
                        help='replace the committed inventory from a build-script run before the rest')
    parser.add_argument('--refresh-residue', action='store_true', help='accept residue additions; review the diff of members and counts')
    parser.add_argument('--expand', metavar='ENTRY',
                        help='with --refresh-residue: the unenumerated entry whose path the new entries enumerate')
    parser.add_argument('--root', type=Path, default=ROOT)
    args = parser.parse_args()
    root = args.root.resolve()
    try:
        if args.check and (args.refresh_residue or args.refresh_inventory):
            raise ValueError('--check refreshes nothing')
        if args.expand and not args.refresh_residue:
            raise ValueError('--expand records an expansion during --refresh-residue')
        exports = request_fields.outputs(root)
        file, heading, destination = publication.timing_section(root)
        exports[GUIDE_EXPORT] = ('// Generated by docs/generate_interface.py from the published guide.\n'
                                 'use super::GuideSection;\n\npub const TIMING: GuideSection = GuideSection {\n'
                                 f'    file: {json.dumps(file)},\n    heading: {json.dumps(heading)},\n'
                                 f'    destination: {json.dumps(destination)},\n}};\n')
        if not args.refresh_inventory:
            for name, value in exports.items():
                path = root / name
                if not path.is_file() or path.read_text() != value:
                    raise ValueError(f'stale {name}; run tests/lib/python.sh {GENERATOR_NAME} --refresh-inventory')
        text = built_inventory(root, exports) if args.refresh_inventory else (root / INVENTORY).read_text()
        inventory = json.loads(text)
        problems = validate(inventory)
        join_problems, report = joins(root, inventory)
        problems += join_problems
        if problems:
            raise ValueError('interface inventory:\n  ' + '\n  '.join(problems))
        baseline = read_json(root, RESIDUE) if (root / RESIDUE).exists() else None
        if baseline is None and not args.refresh_residue:
            raise ValueError(f'{RESIDUE} is missing; record it with --refresh-residue and review it')
        current = residue(inventory, report, (baseline or {}).get('expansions', []))
        added = sorted(flat(current['classes']) - flat(baseline['classes'])) if baseline is not None else []
        if added and not args.refresh_residue:
            raise ValueError('new residue members need --refresh-residue and a reviewed diff:\n  '
                             + '\n  '.join(f'{path}: {member}' for path, member in added))
        current['expansions'] = expanded(baseline, inventory, args.expand, added)
        current['identifiers'] = sorted(all_ids(inventory))
        values = {**exports, INVENTORY: text, JOINS: canonical(report), RESIDUE: canonical(current)}
        stale = [name for name, value in values.items() if not (root / name).exists() or (root / name).read_text() != value]
        if args.check:
            if stale:
                raise ValueError('stale: ' + ', '.join(stale) + f'; run tests/lib/python.sh {GENERATOR_NAME}')
        else:
            for name in stale:
                (root / name).write_text(values[name])
                print(f'wrote {name}', flush=True)
        print(f'ok: interface inventory: {len(all_ids(inventory))} identifiers, {len(inventory["cards"])} cards, '
              f'{len(report["cases"])} cases, {len(report["mutations"])} mutations; committed copies current')
    except (ValueError, OSError, KeyError) as error:
        parser.exit(1, f'interface: {error}\n')


if __name__ == '__main__':
    sys.exit(main())
