#!/usr/bin/env python3
"""Seed shared curriculum documents into the configured Firestore project.

Safe by default: use ``--apply`` to write. The command uses the Firebase
Admin SDK credentials already used by the backend; it never needs a web API
key and never prints credential values.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import firebase_admin
from firebase_admin import credentials, firestore

ROOT = Path(__file__).resolve().parents[1]
COLLECTIONS = {
    'levels': 'curriculumLevels',
    'topics': 'curriculumTopics',
    'exercises': 'curriculumExercises',
    'introductions': 'curriculumIntroductions',
}


def load_json(path: Path):
    with path.open(encoding='utf-8') as stream:
        return json.load(stream)


def credentials_for(project_id: str):
    raw = os.environ.get('FIREBASE_SERVICE_ACCOUNT_JSON', '').strip()
    path = os.environ.get('GOOGLE_APPLICATION_CREDENTIALS', '').strip()
    if raw:
        value = json.loads(raw)
        if value.get('project_id') != project_id:
            raise SystemExit('Service-account project_id does not match FIREBASE_PROJECT_ID.')
        return credentials.Certificate(value)
    if path:
        value = credentials.Certificate(path)
        if value.project_id != project_id:
            raise SystemExit('Service-account project does not match FIREBASE_PROJECT_ID.')
        return value
    return credentials.ApplicationDefault()


def records(course, inventory):
    topics = inventory.get('topics', [])
    blueprints = course.get('blueprints', [])
    levels = {}
    for topic in topics:
        level = topic.get('level', 'A1')
        levels.setdefault(level, {
            'level': level,
            'courseVersion': course.get('version'),
            'status': course.get('status', 'draft'),
        })
    for level in sorted({item.get('level', 'A1') for item in course.get('units', [])}):
        levels.setdefault(level, {
            'level': level,
            'courseVersion': course.get('version'),
            'status': course.get('status', 'draft'),
        })
    yield 'levels', [(key, value) for key, value in levels.items()]
    yield 'topics', [(item['id'], item) for item in topics if item.get('id')]
    yield 'exercises', [(item['id'], item) for item in blueprints if item.get('id')]

    # Introductions are generated and cached on demand. This collection is
    # intentionally empty during the static curriculum seed.
    yield 'introductions', []


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project-id', default=os.environ.get('FIREBASE_PROJECT_ID', ''))
    parser.add_argument('--course', default=str(ROOT / 'work/compiled/course.json'))
    parser.add_argument('--inventory', default=str(ROOT / 'work/compiled/inventory.json'))
    parser.add_argument('--apply', action='store_true', help='write documents; otherwise only report counts')
    args = parser.parse_args()
    if not args.project_id:
        raise SystemExit('Set FIREBASE_PROJECT_ID or pass --project-id.')

    course = load_json(Path(args.course))
    inventory = load_json(Path(args.inventory))
    batches = list(records(course, inventory))
    counts = {name: len(items) for name, items in batches}
    mode = 'Writing' if args.apply else 'Dry run'
    print(f'{mode} curriculum seed for {args.project_id}: {counts}')
    if not args.apply:
        print('No documents changed. Re-run with --apply to write these records.')
        return

    app_name = 'kleinschritt-seed'
    try:
        try:
            app = firebase_admin.get_app(app_name)
        except ValueError:
            app = firebase_admin.initialize_app(credentials_for(args.project_id), {'projectId': args.project_id}, name=app_name)
        client = firestore.client(app)
    except Exception as error:
        if 'DefaultCredentialsError' in type(error).__name__ or 'default credentials' in str(error).lower():
            raise SystemExit(
                'No Firebase Admin credentials were found. Set GOOGLE_APPLICATION_CREDENTIALS '
                'to a service-account JSON path, or set FIREBASE_SERVICE_ACCOUNT_JSON, then retry. '
                'The Firebase web config cannot authorize Firestore writes.'
            ) from None
        raise
    batch = client.batch()
    pending = 0
    written = 0
    for kind, items in batches:
        collection = COLLECTIONS[kind]
        for key, value in items:
            batch.set(client.collection(collection).document(key), value, merge=True)
            pending += 1
            written += 1
            if pending == 450:
                batch.commit()
                batch = client.batch()
                pending = 0
    if pending:
        batch.commit()
    print(f'Wrote {written} shared curriculum documents.')


if __name__ == '__main__':
    main()
