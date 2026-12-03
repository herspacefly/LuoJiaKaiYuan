"""Static checks for the LuoJia Gitea UI layer (infra/platform/gitea-custom)."""
import configparser
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CUSTOM = ROOT / 'gitea-custom'
# Strings that expose internal staging / development status to end users.
DEV_MARKERS = ('受控开发', '受控演示', '单服务器', '演示版本', 'T-A0', 'T-B0', 'T-C0', 'T-D0', '临时验收')


def app_ini():
    cfg = configparser.ConfigParser(interpolation=None, strict=False)
    cfg.read_string('[DEFAULT]\n' + (ROOT / 'gitea.app.ini').read_text())
    return cfg


class GiteaCustomTests(unittest.TestCase):
    def test_registered_themes_exist_and_are_complete(self):
        cfg = app_ini()
        themes = [t.strip() for t in cfg.get('ui', 'THEMES').split(',')]
        self.assertIn(cfg.get('ui', 'DEFAULT_THEME'), themes)
        for name in themes:
            css = (CUSTOM / f'public/assets/css/theme-{name}.css').read_text()
            self.assertIn('gitea-theme-meta-info', css, name)
            # Complete variable set copied from stock theme, not just overrides.
            for var in ('--color-primary:', '--color-diff-added-row-bg', '--color-syntax-keyword', '--color-nav-bg:'):
                self.assertIn(var, css, f'{name} missing {var}')

    def test_referenced_assets_exist(self):
        refs = set()
        for tmpl in CUSTOM.rglob('*.tmpl'):
            text = tmpl.read_text()
            refs |= {('img/luojia/' + m) for m in re.findall(r'\{\{\$img\}\}/([\w.-]+)', text)}
            refs |= set(re.findall(r'AssetUrlPrefix\}\}/((?:css|js|img)/[\w./-]+?)(?:\?|")', text))
        css = (CUSTOM / 'public/assets/css/luojia.css').read_text()
        refs |= {'img/' + m for m in re.findall(r'url\("\.\./img/([\w./-]+)"\)', css)}
        self.assertTrue(refs)
        for ref in sorted(refs):
            self.assertTrue((CUSTOM / 'public/assets' / ref).is_file(), ref)

    def test_no_development_markers_visible_to_users(self):
        cfg = app_ini()
        self.assertEqual(cfg.get('DEFAULT', 'APP_NAME'), '珞珈开源')
        for key in ('SHOW_FOOTER_VERSION', 'SHOW_FOOTER_POWERED_BY', 'SHOW_FOOTER_TEMPLATE_LOAD_TIME'):
            self.assertEqual(cfg.get('other', key).lower(), 'false', key)
        for path in CUSTOM.rglob('*'):
            if 'node_modules' in path.parts or '__pycache__' in path.parts or '.vite' in path.parts:
                continue
            if path.is_file() and path.suffix in {'.tmpl', '.css', '.js'}:
                text = path.read_text()
                for marker in DEV_MARKERS:
                    self.assertNotIn(marker, text, f'{path.relative_to(ROOT)} contains {marker}')
        for tmpl in CUSTOM.rglob('*.tmpl'):
            if 'node_modules' not in tmpl.parts:
                self.assertNotIn('docs.gitea.com', tmpl.read_text(), tmpl.name)

    def test_custom_dir_is_mounted_read_only(self):
        compose = (ROOT / 'compose.yaml').read_text()
        self.assertIn('./gitea-custom:/var/lib/gitea/custom:ro', compose)

    def test_script_uses_csp_nonce(self):
        header = (CUSTOM / 'templates/custom/header.tmpl').read_text()
        self.assertIn('nonce="{{ctx.CspScriptNonce}}"', header)
        self.assertIn('luojia-onboarding.css', header)
        footer = (CUSTOM / 'templates/custom/footer.tmpl').read_text()
        self.assertEqual(footer.count('nonce="{{ctx.CspScriptNonce}}"'), 6)
        self.assertIn('luojia-repo-review.js', footer)
        self.assertIn('luojia-lfs.js', footer)
        self.assertIn('luojia-file-view.js', footer)
        self.assertIn('luojia-onboarding.js', footer)

    def test_onboarding_has_stable_navigation_targets(self):
        navbar = (CUSTOM / 'templates/base/head_navbar.tmpl').read_text()
        for target in ('create-menu', 'create-repository', 'help-entry'):
            self.assertIn(f'data-lj-onboarding-target="{target}"', navbar)
        self.assertIn('data-lj-onboarding-user="{{.SignedUser.Name}}"', navbar)
        self.assertIn('帮助与新手引导', navbar)

        script = (CUSTOM / 'public/assets/luojia-onboarding.js').read_text()
        stylesheet = (CUSTOM / 'public/assets/css/luojia-onboarding.css').read_text()
        self.assertIn('prefers-reduced-motion: reduce', stylesheet)
        self.assertIn("localStorage", script)
        self.assertNotIn('innerHTML', script)

    def test_assistant_mount_is_shared_by_admin_and_regular_pages(self):
        header = (CUSTOM / 'templates/custom/header.tmpl').read_text()
        footer = (CUSTOM / 'templates/custom/footer.tmpl').read_text()
        navbar = (CUSTOM / 'templates/base/head_navbar.tmpl').read_text()
        self.assertIn('name="luojia-assistant-account"', header)
        self.assertIn('{{.SignedUser.ID}}', header)
        self.assertIn('data-luojia-assistant', footer)
        self.assertIn('data-assistant-repository-id="{{.Repository.ID}}"', footer)
        self.assertNotIn('data-lj-chat-entry', navbar)


if __name__ == '__main__':
    unittest.main()
