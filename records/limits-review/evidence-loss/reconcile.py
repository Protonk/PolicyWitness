"""Reconcile the evidence-loss inventory with the limits manifest.

    tests/lib/python.sh records/limits-review/evidence-loss/reconcile.py [REVISION]

Reads docs/limits.json at REVISION (default HEAD) and the tables under
"## Evidence-loss inventory" in ../evidence-loss.md. Every manifest ID must
appear exactly once across the five loss kinds and the remaining-ID table.
Each loss-kind row lists IDs followed by their values and units in order.
The remaining-ID table lists IDs by reason and has no numerical column.
Exits 1 and names each discrepancy.
"""
import json
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def main():
    revision = sys.argv[1] if len(sys.argv) > 1 else 'HEAD'
    manifest = json.loads(subprocess.check_output(['git', 'show', f'{revision}:docs/limits.json'], cwd=ROOT))
    rows = {row['id']: row for row in manifest['limits']}
    text = (HERE.parent / 'evidence-loss.md').read_text()
    section = text.split('## Evidence-loss inventory', 1)[1]
    section = section.split('\n## ', 1)[0]
    kind, seen, problems, counts = None, [], [], {}
    for line in section.splitlines():
        if line.startswith('### '):
            kind = line[4:].strip()
            continue
        if not line.startswith('| ') or line.startswith('| ---') or line.startswith('| IDs') or line.startswith('| Reason'):
            continue
        cells = [cell.strip() for cell in line.strip('|').split(' | ')]
        id_cell = cells[1] if kind == 'Remaining IDs by reason' else cells[0]
        ids = re.findall(r'`([a-z0-9_]+)`', id_cell)
        seen.extend(ids)
        counts[kind] = counts.get(kind, 0) + len(ids)
        if kind == 'Remaining IDs by reason':
            continue
        values = [value.strip() for value in cells[1].split(';')]
        if len(values) != len(ids):
            problems.append(f'{ids}: {len(values)} values for {len(ids)} IDs')
            continue
        for limit, value in zip(ids, values):
            if limit not in rows:
                continue
            number, _, unit = value.partition(' ')
            expected = rows[limit]
            if int(number.replace(',', '')) != expected['value'] or unit != expected['unit']:
                problems.append(f"{limit}: table says {value}, manifest {expected['value']} {expected['unit']}")
    duplicates = sorted({limit for limit in seen if seen.count(limit) > 1})
    missing = sorted(set(rows) - set(seen))
    extra = sorted(set(seen) - set(rows))
    problems += [f'duplicate: {limit}' for limit in duplicates]
    problems += [f'missing: {limit}' for limit in missing]
    problems += [f'not in manifest: {limit}' for limit in extra]
    print(json.dumps({'revision': revision, 'manifest_ids': len(rows), 'table_ids': len(seen),
                      'distinct_table_ids': len(set(seen)), 'by_section': counts, 'problems': problems}, indent=1))
    sys.exit(1 if problems else 0)


if __name__ == '__main__':
    main()
