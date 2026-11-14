"""Synthetic HTML adversaries for the exact native SSH key ownership proof."""
import unittest

import run
import signing


class SigningBindingTests(unittest.TestCase):
    def test_verified_badge_on_another_key_cannot_verify_the_requested_key(self):
        page = signing.parse_keys_page(b'''<div id="keys-ssh">
          <div class="item"><code>SHA256:owned</code><a href="?verify_ssh=SHA256%3Aowned">verify</a></div>
          <div class="item"><code>SHA256:other</code><svg class="octicon octicon-verified"></svg></div></div>''')
        self.assertFalse(page.card_for('SHA256:owned')['verified'])
        self.assertTrue(page.card_for('SHA256:other')['verified'])

    def test_duplicate_or_prefix_fingerprints_do_not_match_the_exact_key(self):
        page = signing.parse_keys_page(b'''<div id="keys-ssh">
          <div class="item">SHA256:owned-prefix</div></div>''')
        with self.assertRaises(run.b03.manage.Refused):
            page.card_for('SHA256:owned')
        page = signing.parse_keys_page(b'''<div id="keys-ssh">
          <div class="item">SHA256:owned</div><div class="item">SHA256:owned</div></div>''')
        with self.assertRaises(run.b03.manage.Refused):
            page.card_for('SHA256:owned')

    def test_challenge_and_hidden_key_fields_remain_in_their_own_form(self):
        page = signing.parse_keys_page(b'''<form><input name="type" value="unrelated"><input readonly value="wrong"></form>
          <form><input name="type" value="verify_ssh"><input name="fingerprint" value="SHA256:owned">
          <input name="content" value="ssh-ed25519 synthetic"><input readonly value="right"></form>''')
        proof = [form for form in page.forms if form['fields'].get('type') == 'verify_ssh']
        self.assertEqual(len(proof), 1)
        self.assertEqual(proof[0]['challenge'], 'right')
        self.assertEqual(proof[0]['fields']['fingerprint'], 'SHA256:owned')


if __name__ == '__main__':
    unittest.main()
