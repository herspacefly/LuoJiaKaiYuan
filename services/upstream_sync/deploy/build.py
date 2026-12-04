"""Build a runtime-only image from an explicit file allowlist (no local secrets)."""
import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--tag', required=True)
    args = parser.parse_args()
    project = Path(__file__).resolve().parents[3]
    modules = {
        'upstream_sync': ['__init__.py', 'api.py', 'git_sync.py', 'queue.py', 'worker.py', 'requirements.lock'],
        'repository_import': ['__init__.py', 'service.py', 'askpass.py'],
        'integration/luojia_gitea': ['__init__.py', 'client.py'],
    }
    with tempfile.TemporaryDirectory(prefix='luojia-repository-image-') as folder:
        context = Path(folder)
        for module, names in modules.items():
            for name in names:
                relative = Path('services') / module / name
                target = context / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(project / relative, target)
        shutil.copytree(project / 'services/upstream_sync/static', context / 'services/upstream_sync/static')
        for name in ['Dockerfile', 'entrypoint.sh']:
            shutil.copy2(Path(__file__).parent / name, context / name)
        subprocess.run(['docker', 'build', '--platform', 'linux/amd64', '--tag', args.tag, str(context)], check=True)


if __name__ == '__main__':
    main()
