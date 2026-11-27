"""Private GitHub mirror import; no public HTTP endpoint is exposed here."""
from .service import import_repository
__all__ = ['import_repository']
