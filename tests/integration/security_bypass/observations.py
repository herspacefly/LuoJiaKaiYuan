"""Record only synthetic error codes, HTTP statuses and harmless ref observations."""
from c03.app import BoundaryError, db


class ObservedChecks:
    def observe(self, **fields):
        if not hasattr(self, 'd09_observations'):
            self.d09_observations = []
        self.d09_observations.append(fields)

    def rejected(self, code, fn, *args):
        with self.assertRaises(BoundaryError) as caught:
            fn(*args)
        self.observe(control='service', expected=code, actual=caught.exception.code,
                     status=caught.exception.status)
        self.assertEqual(caught.exception.code, code)
        db.session.rollback()

    def http(self, path, method='GET', data=None, headers=None):
        response = super().http(path, method, data, headers)
        body = response.get_json(silent=True)
        error = body.get('error') if isinstance(body, dict) else None
        self.observe(control='http', method=method, path=path, status=response.status_code,
                     error_code=error.get('code') if isinstance(error, dict) else None)
        return response
