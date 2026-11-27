"""Local JSON cache; never silently uses expired data."""
import hashlib
import json
from pathlib import Path
import time


class Cache:
    def __init__(self, directory=None):
        self.directory = Path(directory) if directory else Path(__file__).resolve().parent / '.cache'
        self.directory.mkdir(parents=True, exist_ok=True)

    def path(self, key):
        digest = hashlib.sha256(json.dumps(key, sort_keys=True).encode()).hexdigest()
        return self.directory / (digest+'.json')

    def get(self, key, max_age):
        try:
            record = json.loads(self.path(key).read_text(encoding='utf-8'))
            age = time.time()-record['saved_at']
            if 0 <= age < max_age:
                return record['data']
        except (OSError, ValueError, KeyError, TypeError):
            pass
        return None

    def put(self, key, data):
        path = self.path(key)
        tmp = path.with_suffix('.tmp')
        tmp.write_text(json.dumps({'saved_at':time.time(), 'data':data}, ensure_ascii=False), encoding='utf-8')
        tmp.replace(path)
