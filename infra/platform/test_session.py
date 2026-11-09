"""Session assertions must not confuse a token-only API or a public page with login."""
import unittest

import verify_session as session


class SessionAssertionTest(unittest.TestCase):
    def test_page_requires_logout_and_exact_owned_identity(self):
        valid = b'<a href="/b02-c-client">me</a><a href="/user/logout">logout</a>'
        self.assertTrue(session.authenticated_page(valid, 'b02-c-client'))
        for body in (b'public page', b'<a href="/b02-c-client">profile</a>',
                     b'<a href="/other">other</a><a href="/user/logout">logout</a>'):
            with self.subTest(body=body):
                self.assertFalse(session.authenticated_page(body, 'b02-c-client'))

    def test_unexpected_redirect_or_server_failure_is_not_a_rejection(self):
        session.require_status(403, 403, 'origin')
        for status in (200, 303, 500):
            with self.subTest(status=status), self.assertRaises(session.manage.Refused):
                session.require_status(status, 403, 'origin')


if __name__ == '__main__':
    unittest.main()
