"""Allow the fixed platform form stylesheet on selected HTML endpoints."""
from base64 import b64encode
from hashlib import sha256
from pathlib import Path


def register_platform_panel(app, *endpoints):
    css = Path(__file__).with_name('templates').joinpath('platform_panel.css').read_text(encoding='utf-8')
    digest = b64encode(sha256(css.encode('utf-8')).digest()).decode('ascii')
    policy = f"{app.config['C03_CONTENT_SECURITY_POLICY']}; style-src 'sha256-{digest}'"
    app.config['C03_CONTENT_SECURITY_POLICY_BY_ENDPOINT'] = {
        **dict.fromkeys(endpoints, policy),
        **app.config.get('C03_CONTENT_SECURITY_POLICY_BY_ENDPOINT', {}),
    }
    app.jinja_env.globals['platform_panel_css'] = css
