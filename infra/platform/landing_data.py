#!/usr/bin/env python3
"""Build the public landing snapshot for the anonymous homepage.

The platform requires sign-in for repository pages, so the public landing island
cannot call the authenticated Gitea API. A root-owned timer reads the local
Gitea database and writes one static JSON file; it contains only public
repository metadata, aggregate counts and release-asset download totals.
"""
import csv
import io
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timezone

CONTAINER = 'luojia-b02-a8a11e8d-postgres-1'
DATABASE = 'gitea'
OWNER = 'gitea'


def query(sql, *, csv_output=False):
    result = subprocess.run(
        ['docker', 'exec', CONTAINER, 'psql', '-U', OWNER, '-d', DATABASE,
         *(['--csv', '--tuples-only', '--command'] if csv_output else ['-Atc']), sql],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=60,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip()[:300])
    return result.stdout


def rows(sql, width):
    # CSV preserves delimiters, quotes and embedded newlines in descriptions.
    for fields in csv.reader(io.StringIO(query(sql, csv_output=True))):
        if len(fields) != width:
            raise RuntimeError('Unexpected landing query column count')
        yield fields


def repo_rows(sql):
    result = []
    for repo_id, owner, name, description, stars, forks, updated in rows(sql, 7):
        full_name = f'{owner}/{name}'
        result.append({
            'id': int(repo_id),
            'full_name': full_name,
            'html_url': f'/{full_name}',
            'description': description,
            'language': '',
            'stars_count': int(stars),
            'forks_count': int(forks),
            'updated_at': datetime.fromtimestamp(int(updated), timezone.utc).isoformat(),
            'owner': {'login': owner, 'avatar_url': '/assets/img/logo.svg'},
        })
    return result


def topic_rows():
    """Topic names that appear on at least one public, unarchived repository."""
    return [{'name': name, 'count': int(count)} for name, count in rows(
        'select t.name, count(distinct rt.repo_id) from topic t '
        'join repo_topic rt on rt.topic_id = t.id '
        'join repository r on r.id = rt.repo_id '
        'where r.is_private = false and r.is_archived = false '
        'group by t.name order by count(distinct rt.repo_id) desc, t.name limit 30', 2)]


def language_rows():
    """Primary languages used by public, unarchived repositories."""
    return [{'name': name, 'count': int(count)} for name, count in rows(
        'select l.language, count(distinct l.repo_id) from language_stat l '
        'join repository r on r.id = l.repo_id '
        'where l.is_primary = true and r.is_private = false and r.is_archived = false '
        'group by l.language order by count(distinct l.repo_id) desc, l.language limit 30', 2)]


def main():
    output = sys.argv[1] if len(sys.argv) > 1 else '/tmp/landing.json'
    recent = repo_rows(
        'select r.id, u.name, r.name, coalesce(r.description, \'\'), r.num_stars, '
        'r.num_forks, r.updated_unix from repository r join "user" u on u.id = r.owner_id '
        'where r.is_private = false and r.is_archived = false '
        'order by r.updated_unix desc limit 12'
    )
    ranking = repo_rows(
        'select r.id, u.name, r.name, coalesce(r.description, \'\'), r.num_stars, '
        'r.num_forks, r.updated_unix from repository r join "user" u on u.id = r.owner_id '
        'where r.is_private = false and r.is_archived = false '
        'order by r.num_stars desc, r.updated_unix desc limit 6'
    )
    total = int((query('select count(*) from repository where is_private = false and is_archived = false') or '0').strip() or 0)
    users = int((query('select count(*) from "user" where type = 0 and is_active = true') or '0').strip() or 0)
    orgs = int((query('select count(*) from "user" where type = 1 and is_active = true') or '0').strip() or 0)
    downloads = {}
    ids = ','.join(str(repo['id']) for repo in ranking) or '0'
    for repo_id, count in rows(
            'select r.repo_id, coalesce(sum(a.download_count), 0) from release r '
            'left join attachment a on a.release_id = r.id '
            f'where r.repo_id in ({ids}) and r.is_draft = false group by r.repo_id', 2):
        downloads[str(repo_id)] = int(count)
    for repo in ranking:
        downloads[repo['full_name']] = downloads.pop(str(repo['id']), 0)

    payload = {
        'repos': recent,
        'ranking': ranking,
        'total': total,
        'users': users,
        'orgs': orgs,
        'downloads': downloads,
        'topics': topic_rows(),
        'languages': language_rows(),
        'generated_at': datetime.now(timezone.utc).isoformat(),
    }
    directory = os.path.dirname(output) or '.'
    os.makedirs(directory, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=directory, prefix='.landing-', suffix='.json')
    try:
        with os.fdopen(handle, 'w', encoding='utf-8') as stream:
            json.dump(payload, stream, ensure_ascii=False, separators=(',', ':'))
            stream.write('\n')
        os.chmod(temporary, 0o644)
        os.replace(temporary, output)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise
    print(f'wrote {output}: {len(recent)} recent, {len(ranking)} ranked')


if __name__ == '__main__':
    main()


