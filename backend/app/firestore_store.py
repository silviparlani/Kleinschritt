"""Owner-scoped Firestore adapter with a per-owner transaction revision.

The existing service uses imperative transaction blocks. Reads are buffered into
an optimistic snapshot; a Firestore transaction verifies its revision before
committing all writes. All application writers must use this adapter. Conflicts
are surfaced rather than replaying application code or external model calls.
"""
from contextlib import contextmanager
from copy import deepcopy
from hashlib import sha256

from google.cloud import firestore

from backend.app.firestore_schema import CURRICULUM_COLLECTIONS


class StoreConflict(Exception):
    pass


COLLECTIONS = frozenset({'profiles', 'blocks', 'targets', 'attempts', 'requests', 'topicChecks',
    'checklistRequests', 'introLessons', 'introRequests', 'topicIntroductions', 'introChats', 'introTutorRequests',
    'topicProgress'})


class FirestoreStore:
    is_cloud = True

    def __init__(self, client, owner_id):
        if not isinstance(owner_id, str) or not owner_id or '/' in owner_id or len(owner_id) > 128:
            raise ValueError('Invalid owner ID')
        self.client, self.owner_id = client, owner_id
        self.root = client.collection('kleinschrittUsers').document(owner_id)
        self.fence = self.root.collection('_meta').document('revision')

    def shared_records(self, kind, limit=5000):
        """Read server-managed curriculum records, if this is a cloud store."""
        collection = CURRICULUM_COLLECTIONS.get(kind)
        if not collection:
            raise ValueError('Invalid shared curriculum collection')
        return [document.to_dict() for document in self.client.collection(collection).limit(limit).stream()]

    def shared_get(self, kind, key):
        collection = CURRICULUM_COLLECTIONS.get(kind)
        if not collection:
            raise ValueError('Invalid shared curriculum collection')
        return self.client.collection(collection).document(key).get().to_dict()

    def shared_put(self, kind, key, value):
        collection = CURRICULUM_COLLECTIONS.get(kind)
        if not collection:
            raise ValueError('Invalid shared curriculum collection')
        self.client.collection(collection).document(key).set(value, merge=True)

    @contextmanager
    def transaction(self):
        initial = self.fence.get().to_dict() or {}
        docs = CloudDocuments(self, initial.get('revision', 0))
        yield docs
        @firestore.transactional
        def commit(transaction):
            current = self.fence.get(transaction=transaction).to_dict() or {}
            if current.get('revision', 0) != docs.revision:
                raise StoreConflict('Data changed during this request.')
            sequence = current.get('nextSequence', 0)
            for (collection, key), value in docs.writes.items():
                reference = docs.reference(collection, key)
                if value is None:
                    transaction.delete(reference)
                else:
                    old = docs.snapshots.get((collection, key))
                    order = old.get('createdOrder') if old else None
                    if order is None:
                        sequence += 1
                        order = sequence
                    transaction.set(reference, {'key': key, 'value': value, 'createdOrder': order})
            if docs.writes:
                transaction.set(self.fence, {'revision': docs.revision + 1, 'nextSequence': sequence})
        commit(self.client.transaction())


class CloudDocuments:
    def __init__(self, store, revision):
        self.store, self.revision = store, revision
        self.snapshots, self.writes = {}, {}

    def reference(self, collection, key):
        if collection not in COLLECTIONS or not isinstance(key, str) or not key or len(key) > 500:
            raise ValueError('Invalid document reference')
        return self.store.root.collection(collection).document(sha256(key.encode()).hexdigest())

    def get(self, collection, key):
        pair = (collection, key)
        reference = self.reference(collection, key)
        if pair in self.writes:
            return deepcopy(self.writes[pair])
        if pair not in self.snapshots:
            self.snapshots[pair] = reference.get().to_dict()
        record = self.snapshots[pair]
        return deepcopy(record['value']) if record else None

    def put(self, collection, key, value):
        self.get(collection, key)
        if value.get('ownerId', self.store.owner_id) != self.store.owner_id:
            raise ValueError('Owner mismatch')
        self.writes[(collection, key)] = deepcopy(value)

    def delete(self, collection, key):
        self.get(collection, key)
        self.writes[(collection, key)] = None

    def all(self, collection, limit=2000):
        if collection not in COLLECTIONS:
            raise ValueError('Invalid collection')
        records = {}
        for document in self.store.root.collection(collection).order_by('createdOrder', direction=firestore.Query.DESCENDING).limit(limit).stream():
            record = document.to_dict()
            pair = (collection, record['key'])
            self.snapshots[pair] = record
            records[record['key']] = (record['createdOrder'], deepcopy(record['value']))
        for (name, key), value in self.writes.items():
            if name != collection:
                continue
            if value is None:
                records.pop(key, None)
            else:
                order = (self.snapshots.get((name, key)) or {}).get('createdOrder', float('inf'))
                records[key] = (order, deepcopy(value))
        return [value for _, value in sorted(records.values(), key=lambda row: row[0], reverse=True)][:limit]
