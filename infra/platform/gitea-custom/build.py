#!/usr/bin/env python3
"""Rebuild the generated LuoJia themes, brand assets and Chinese locale.

Generated files (committed, so deployment needs no build step):
  public/assets/img/{logo,favicon}.svg, {logo,favicon,apple-touch-icon}.png
  public/assets/img/luojia/*.svg          brand marks and auxiliary patterns
  public/assets/css/theme-luojia-{light,dark,auto}.css
  options/locale/locale_zh-CN.json        stock Chinese with platform terminology

Inputs:
  --brand DIR   WHU visual-identity package (folders 校徽/校名/校标组合/校训/辅助图形,
                each with 01-ai/*.ai; AI files are PDF-compatible)
  --gitea BIN   Gitea binary of the deployed version (stock theme variables are
                extracted from it, so a Gitea upgrade = re-run this script)

Requires PyMuPDF (`uv pip install pymupdf`). Hand-written sources are
theme-overrides.json, public/assets/css/luojia.css, public/assets/js/luojia.js
and templates/.
"""
import argparse
import json
import re
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
IMG = HERE / 'public/assets/img'
CSS = HERE / 'public/assets/css'
LOCALE = Path('options/locale/locale_zh-CN.json')

# output name -> (source folder, file prefix)
BRAND = {
    'emblem': ('校徽', '1.1-'),
    'emblem-white': ('校徽', '1.4-'),
    'lockup-white': ('校标组合', '3.2.3'),
    'lockup': ('校标组合', '3.2.1'),
    'lockup-en-white': ('校标组合', '3.1.3'),
    'name-white': ('校名', '2.2.3'),
    'motto': ('校训', '4.1-'),
    'motto-white': ('校训', '4.3-'),
    'pattern-shouduan': ('辅助图形', '7.1'),
    'pattern-yunlei': ('辅助图形', '7.2'),
    'pattern-xieshan': ('辅助图形', '7.3'),
    'pattern-xiangyun': ('辅助图形', '7.4'),
    'pattern-zanjian': ('辅助图形', '7.5'),
}


def cropped(page, pymupdf):
    rect = pymupdf.Rect()
    for drawing in page.get_drawings():
        r = drawing['rect']
        if r.width >= page.rect.width * 0.98 and r.height >= page.rect.height * 0.98:
            continue  # artboard background
        rect |= r
    return pymupdf.Rect(rect.x0 - 2, rect.y0 - 2, rect.x1 + 2, rect.y1 + 2) & page.rect


def to_svg(page, rect):
    svg = page.get_svg_image(text_as_path=True)
    svg = re.sub(r'viewBox="[^"]*"', f'viewBox="{rect.x0:.2f} {rect.y0:.2f} {rect.width:.2f} {rect.height:.2f}"', svg, count=1)
    svg = re.sub(r'(<svg[^>]*?)\swidth="[^"]*"', r'\1 width="%.2f"' % rect.width, svg, count=1)
    svg = re.sub(r'(<svg[^>]*?)\sheight="[^"]*"', r'\1 height="%.2f"' % rect.height, svg, count=1)
    svg = re.sub(r'\s+xmlns:inkscape="[^"]*"|\s+inkscape:[a-z]+="[^"]*"', '', svg)
    return re.sub(r'>\s+<', '><', svg)


def build_brand(brand_dir):
    import pymupdf
    out = IMG / 'luojia'
    out.mkdir(parents=True, exist_ok=True)
    pages = {}
    for name, (folder, prefix) in BRAND.items():
        [src] = [p for p in (brand_dir / folder / '01-ai').glob(prefix + '*.ai')]
        page = pymupdf.open(src)[0]
        rect = cropped(page, pymupdf)
        (out / f'{name}.svg').write_text(to_svg(page, rect))
        pages[name] = (page, rect)
    emblem = (out / 'emblem.svg').read_text()
    (IMG / 'logo.svg').write_text(emblem)
    (IMG / 'favicon.svg').write_text(emblem)
    page, rect = pages['emblem']
    for file, px in (('favicon.png', 192), ('apple-touch-icon.png', 180), ('logo.png', 512)):
        page.get_pixmap(clip=rect, dpi=max(1, round(72 * px / rect.width)), alpha=True).save(str(IMG / file))


def ladder(hex_color, dark):
    def mix(a, b, t):
        a = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
        b = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
        return '#' + ''.join(f'{round(x + (y - x) * t):02x}' for x, y in zip(a, b))
    steps = (.1, .2, .3, .4, .6, .8, .94)
    darker, lighter = ('#ffffff', '#000000') if dark else ('#000000', '#ffffff')
    out = {}
    for i, t in enumerate(steps, 1):
        out[f'dark-{i}'] = mix(hex_color, darker, t)
        out[f'light-{i}'] = mix(hex_color, lighter, t)
    for a in range(10, 100, 10):
        out[f'alpha-{a}'] = hex_color + f'{round(a * 2.55):02x}'
    return out


def vars_block(spec, dark):
    values = dict(spec['vars'])
    for name in ('primary', 'secondary-accent'):
        if name in spec.get('ladders', {}):
            base = spec['ladders'][name]
            values[name] = base
            values.update({f'{name}-{k}': v for k, v in ladder(base, dark).items()})
    return ':root{' + ';'.join(f'--color-{k}:{v}' for k, v in values.items()) + '}'


def build_themes(gitea_bin):
    overrides = json.loads((HERE / 'theme-overrides.json').read_text())
    with tempfile.TemporaryDirectory() as tmp:
        stock = {}
        for flavor in ('light', 'dark'):
            listing = subprocess.run([gitea_bin, 'embedded', 'list', f'public/assets/css/theme-gitea-{flavor}.*'],
                                     check=True, capture_output=True, text=True).stdout.split()
            [asset] = [x for x in listing if re.fullmatch(rf'public/assets/css/theme-gitea-{flavor}\.[^/]+\.css', x)]
            subprocess.run([gitea_bin, 'embedded', 'extract', '--destination', tmp, '--overwrite', asset],
                           check=True, capture_output=True)
            text = (Path(tmp) / asset).read_text()
            stock[flavor] = re.sub(r'gitea-theme-meta-info\{[^}]*\}', '', text)
    names = overrides['names']
    body = {f: stock[f] + '\n' + vars_block(overrides[f], f == 'dark') for f in ('light', 'dark')}
    header = '/* Generated by infra/platform/gitea-custom/build.py from the stock Gitea theme; edit theme-overrides.json */\n'
    for flavor in ('light', 'dark'):
        meta = f'gitea-theme-meta-info{{--theme-display-name:"{names[flavor]}";--theme-color-scheme:"{flavor}"}}\n'
        (CSS / f'theme-luojia-{flavor}.css').write_text(header + meta + body[flavor] + '\n')
    meta = f'gitea-theme-meta-info{{--theme-display-name:"{names["auto"]}";--theme-color-scheme:"auto"}}\n'
    (CSS / 'theme-luojia-auto.css').write_text(
        header + meta + '@media (prefers-color-scheme: light){' + body['light'] + '}\n'
        '@media (prefers-color-scheme: dark){' + body['dark'] + '}\n')


def build_locale(gitea_bin):
    # Gitea uses the custom file in place of the entire embedded locale.
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([gitea_bin, 'embedded', 'extract', '--destination', tmp, str(LOCALE)],
                       check=True, capture_output=True)
        stock = json.loads((Path(tmp) / LOCALE).read_text())

    locale = {
        key: (value.replace('张工单', '个问题')
              .replace('工单', '问题')
              .replace('议题', '问题')
              .replace('拉取请求', '合并请求'))
        for key, value in stock.items()
    }
    locale.update({
        'dashboard': '工作台',
        'home.switch_dashboard_context': '切换工作台',
        'repo.issues.dependency.issue_close_blocked': '请先关闭它依赖的未解决问题。',
        'repo.release.releases': '发布',
    })
    destination = HERE / LOCALE
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(locale, ensure_ascii=False, indent=2) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--brand', type=Path, help='WHU visual identity folder')
    parser.add_argument('--gitea', help='Gitea binary matching the deployed version')
    parser.add_argument('--locale-only', action='store_true', help='extract and update only the Chinese locale with --gitea')
    args = parser.parse_args()
    if not (args.brand or args.gitea):
        parser.error('nothing to do: pass --brand and/or --gitea')
    if args.locale_only and (not args.gitea or args.brand):
        parser.error('--locale-only requires only --gitea')
    CSS.mkdir(parents=True, exist_ok=True)
    if args.brand:
        build_brand(args.brand)
    if args.gitea:
        if not args.locale_only:
            build_themes(args.gitea)
        build_locale(args.gitea)


if __name__ == '__main__':
    main()
