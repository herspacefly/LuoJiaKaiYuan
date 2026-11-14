"""Prove ownership of disposable actor SSH keys through Gitea's native UI.

Gitea 28.3.0 accepts registered keys for SSH authentication but uses only keys
whose ownership has been verified for contributor commit signatures. The public
key API does not expose that flag; the protected keys page renders it directly.
The caller separately verifies each signed candidate through the commit API.
"""
from __future__ import annotations

from html.parser import HTMLParser
import re
import urllib.parse

import verify_collaboration as b03


class KeysPage(HTMLParser):
    """Read native form fields and the verified badge for one exact key card."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.forms = []
        self.form = None
        self.cards = []
        self.card = None
        self.depth = 0
        self.keys_depth = None
        self.card_depth = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'div':
            self.depth += 1
            if attrs.get('id') == 'keys-ssh':
                self.keys_depth = self.depth
            elif (self.keys_depth is not None and self.depth == self.keys_depth + 1
                    and 'item' in attrs.get('class', '').split()):
                self.card = {'text': [], 'verified': False, 'verification_links': []}
                self.card_depth = self.depth
        if tag == 'form':
            self.form = {'fields': {}, 'challenge': None}
        if tag == 'input' and self.form is not None:
            if attrs.get('name'):
                self.form['fields'][attrs['name']] = attrs.get('value', '')
            elif 'readonly' in attrs:
                self.form['challenge'] = attrs.get('value')
        if self.card is not None:
            if tag == 'svg' and 'octicon-verified' in attrs.get('class', '').split():
                self.card['verified'] = True
            if tag == 'a' and 'verify_ssh=' in attrs.get('href', ''):
                query = urllib.parse.parse_qs(urllib.parse.urlsplit(attrs['href']).query)
                self.card['verification_links'].extend(query.get('verify_ssh', []))

    def handle_endtag(self, tag):
        if tag == 'form' and self.form is not None:
            self.forms.append(self.form)
            self.form = None
        if tag == 'div':
            if self.card_depth == self.depth:
                self.cards.append(self.card)
                self.card = None
                self.card_depth = None
            if self.keys_depth == self.depth:
                self.keys_depth = None
            self.depth -= 1

    def handle_data(self, data):
        if self.card is not None:
            self.card['text'].append(data)

    def card_for(self, fingerprint):
        matches = [card for card in self.cards
                   if fingerprint in [word for fragment in card['text'] for word in fragment.split()]]
        b03.require(len(matches) == 1, 'D02_SIGNING_KEY_CARD_AMBIGUOUS')
        return matches[0]


def parse_keys_page(body):
    page = KeysPage()
    page.feed(body.decode('utf-8', errors='strict'))
    return page


def verify_actor_key(ctx, role, web):
    """Return safe metadata after the exact actor proves ownership of its key.

    Only native Web and official key-list APIs are used. The challenge and
    resulting signature stay in memory and are never returned to the caller.
    """
    b03.require(role in ('write', 'admin'), 'D02_SIGNING_UNEXPECTED_ROLE')
    account = ctx.accounts[role]
    _, principal, _ = ctx.api.request('GET', '/api/v1/user', token=account['token'])
    b03.require(principal.get('login') == account['username'] and principal.get('is_admin') is False,
                'D02_SIGNING_TOKEN_PRINCIPAL')
    _, keys, _ = ctx.api.request('GET', '/api/v1/user/keys', token=account['token'])
    b03.require(isinstance(keys, list), 'D02_SIGNING_KEY_LIST_SHAPE')
    matches = [key for key in keys if key.get('title') == 'td02-' + role]
    b03.require(len(matches) == 1, 'D02_SIGNING_KEY_LIST_AMBIGUOUS')
    key = matches[0]
    b03.require(type(key.get('id')) is int and key['id'] > 0
                and key.get('user', {}).get('login') == account['username']
                and key.get('user', {}).get('id') == principal.get('id'), 'D02_SIGNING_KEY_OWNER')
    fingerprint = key.get('fingerprint')
    b03.require(isinstance(fingerprint, str) and re.fullmatch(r'SHA256:[A-Za-z0-9+/]{20,80}', fingerprint),
                'D02_SIGNING_FINGERPRINT_FORMAT')
    local_public = account['key'].with_suffix('.pub').read_text().strip()
    b03.require(key.get('key', '').split()[:2] == local_public.split()[:2], 'D02_SIGNING_WRONG_PUBLIC_KEY')
    target = '/user/settings/keys'
    query = urllib.parse.urlencode({'verify_ssh': fingerprint})
    status, body = web(target + '?' + query)
    b03.require(status == 200, 'D02_SIGNING_CHALLENGE_PAGE_STATUS')
    page = parse_keys_page(body)
    card = page.card_for(fingerprint)
    b03.require(card['verified'] is False, 'D02_SIGNING_KEY_ALREADY_VERIFIED')
    forms = [form for form in page.forms if form['fields'].get('type') == 'verify_ssh'
             and form['fields'].get('fingerprint') == fingerprint]
    b03.require(len(forms) == 1, 'D02_SIGNING_CHALLENGE_FORM_AMBIGUOUS')
    form = forms[0]
    challenge = form['challenge']
    b03.require(isinstance(challenge, str) and 1 <= len(challenge) <= 512
                and '\n' not in challenge and '\r' not in challenge, 'D02_SIGNING_CHALLENGE_FORMAT')
    b03.require(form['fields'].get('content', '').split()[:2] == local_public.split()[:2],
                'D02_SIGNING_CHALLENGE_WRONG_KEY')
    # stdin has no added newline, matching Gitea's own echo -n instructions.
    result = b03.manage.run(['ssh-keygen', '-Y', 'sign', '-n', 'gitea', '-f', str(account['key'])],
                             timeout=20, input=challenge)
    b03.require(result.returncode == 0 and result.stdout.startswith('-----BEGIN SSH SIGNATURE-----')
                and result.stdout.rstrip().endswith('-----END SSH SIGNATURE-----'), 'D02_SIGNING_CHALLENGE_SIGN_FAILED')
    fields = {**form['fields'], 'signature': result.stdout}
    status, _ = web(target, fields)
    b03.require(status == 303 and urllib.parse.urlsplit(web.last_location).path == target,
                'D02_SIGNING_CHALLENGE_REJECTED')
    status, body = web(target)
    b03.require(status == 200, 'D02_SIGNING_READBACK_PAGE_STATUS')
    card = parse_keys_page(body).card_for(fingerprint)
    # This badge is rendered only by the backend's .Verified branch, bound to
    # the exact fingerprint card. A generic success flash or 303 is insufficient.
    b03.require(card['verified'] is True and fingerprint not in card['verification_links'],
                'D02_SIGNING_KEY_NOT_VERIFIED')
    return {'key_id': key['id'], 'verified': True,
            'verification_readback': 'native protected key card .Verified badge',
            'ownership_proof': 'actor-signed native challenge; namespace gitea'}
