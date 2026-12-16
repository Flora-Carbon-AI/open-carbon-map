"""Private review only: explicitly cleared Plan Vivo/ICR metadata, with no network access.

The operator must verify written reuse permission. The manifest attests to that
clearance; a successfully generated review file does not confer permission.
"""
import argparse
import hashlib
import json
import os
import re
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

HOSTS = {'Plan Vivo': {'planvivo.org', 'www.planvivo.org'},
         'ICR': {'carbonregistry.com', 'www.carbonregistry.com'}}
FIELDS = {'registry', 'id', 'title', 'country', 'status', 'source_url'}


def prepare(base, batch, manifest, digest):
    if not isinstance(batch, list) or not batch:
        raise ValueError('Expected a nonempty batch array')
    if not isinstance(manifest, dict) or manifest.get('schema') != 1 or manifest.get('sha256') != digest:
        raise ValueError('Manifest hash, schema or batch mismatch')
    approvals = manifest.get('approvals')
    if not isinstance(approvals, dict):
        raise ValueError('Registry attestations missing')
    features = base['features']
    ids = {feature['properties']['id'].casefold() for feature in features}
    additions = []
    for i, row in enumerate(batch, 1):
        if not isinstance(row, dict) or row.keys() != FIELDS:
            raise ValueError(f'Record {i}: unexpected fields or missing required fields')
        if any(not isinstance(v, str) or not v.strip() or len(v) > 400
               or any(ord(c) < 32 or ord(c) == 127 for c in v) for v in row.values()):
            raise ValueError(f'Record {i}: invalid or empty text field')
        registry = row['registry']
        url = urlsplit(row['source_url'])
        if (registry not in HOSTS or url.scheme != 'https' or url.netloc not in HOSTS[registry]
                or len(url.path) <= 1 or url.query or url.fragment or row['source_url'] != row['source_url'].strip()):
            raise ValueError(f'Record {i}: registry or official provenance URL not recognized')
        approval = approvals.get(registry)
        if (not isinstance(approval, dict) or approval.get('allow_republication') is not True
                or not isinstance(approval.get('approval_reference'), str)
                or not approval['approval_reference'].strip()):
            raise ValueError(f'Record {i}: explicit written approval reference missing')
        if not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}', row['id']):
            raise ValueError(f'Record {i}: invalid registry ID syntax')
        prefix = 'PV' if registry == 'Plan Vivo' else 'ICR'
        identifier = f'{prefix}:{row["id"]}'
        if identifier.casefold() in ids:
            raise ValueError(f'Record {i}: duplicate registry ID')
        ids.add(identifier.casefold())
        additions.append({'type': 'Feature', 'geometry': None, 'properties': {
            'id': identifier, 'name': row['title'], 'registry': registry, 'precision': 'none',
            'type': 'other', 'country': row['country'], 'status': row['status'], 'url': row['source_url'],
        }})
    merged = [*features, *additions]
    props = [r['properties'] for r in merged]
    metadata = {**base['metadata'], 'projects': len(merged),
                'with_boundary': sum(r['precision'] == 'derived_boundary' for r in props),
                'country_only': sum(r['precision'] == 'country_only' for r in props),
                'unplaced': sum(r['precision'] == 'none' for r in props),
                'registries': dict(Counter(r['registry'] for r in props)),
                'types': dict(Counter(r['type'] for r in props))}
    return {**base, 'metadata': metadata, 'features': merged}, dict(Counter(
        r['properties']['registry'] for r in additions))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, required=True)
    parser.add_argument('--approved-batch', type=Path, required=True)
    parser.add_argument('--permission-manifest', type=Path, required=True)
    parser.add_argument('--review-output', type=Path, help='Optional new offline .review.json; never publish directly')
    args = parser.parse_args()
    try:
        raw = args.approved_batch.read_bytes()
        result, counts = prepare(json.loads(args.base.read_bytes()), json.loads(raw),
                                 json.loads(args.permission_manifest.read_bytes()),
                                 hashlib.sha256(raw).hexdigest())
        if args.review_output:
            target = args.review_output.resolve()
            if {'public', '.git'} & set(target.parts) or not target.name.endswith('.review.json'):
                raise ValueError('Output must be outside public and end in .review.json')
            fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, 'w', encoding='utf-8') as stream:
                json.dump(result, stream, ensure_ascii=False, allow_nan=False)
        print(json.dumps({'approved_records': counts, 'review_project_total': result['metadata']['projects']}))
    except (KeyError, TypeError, json.JSONDecodeError, UnicodeError, OSError):
        parser.exit(2, 'Invalid input file, base schema or output path. No record details logged.\n')
    except ValueError as e:
        parser.exit(2, str(e) + '\n')


if __name__ == '__main__':
    main()
