"""Verify control A without overwriting any saved references."""
import hashlib
import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
expected = json.loads((root / 'evaluation/control-a.json').read_text())
def digest(data):
    return hashlib.sha256(data).hexdigest()

for name, reference in expected['files'].items():
    if digest((root / name).read_bytes()) != reference:
        sys.exit(f'Control mismatch: {name}')
sys.path.insert(0, str(root / 'meridian'))
from app import build

actual = {name: digest(body.encode()) for name, body in build().items()}
if actual != expected['generated']:
    sys.exit('Control mismatch: generated resources changed')
print(f"Control A matches {len(actual)} generated resources and {len(expected['files'])} reference files.")
