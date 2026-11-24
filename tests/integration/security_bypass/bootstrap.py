"""Import reviewed control-plane fixtures; never import submitted repositories."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
for name in (
    'services/integration', 'services/integration/c03', 'services/integration/c04',
    'services/integration/c08', 'services/integration/c09', 'services/scanner',
    'services/integration/c08/tests', 'services/integration/c09/tests',
    'infra/runner',
):
    sys.path.insert(0, str(ROOT / name))
