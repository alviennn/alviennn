import base64
import collections
import html
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

RULES = {
    'React': 'react',
    'Next.js': 'next',
    'Vue': 'vue',
    'Angular': '@angular/core',
    'Tailwind CSS': 'tailwindcss',
    'Vite': 'vite',
    'Express': 'express',
    'NestJS': '@nestjs/core',
    'Laravel': 'laravel/framework',
    'Flutter': 'sdk: flutter',
    'Django': 'django',
    'FastAPI': 'fastapi',
    'Flask': 'flask',
    'Spring Boot': 'spring-boot',
    'Firebase': 'firebase',
    'Prisma': 'prisma',
}


def api(path):
    headers = {
        'Accept': 'application/vnd.github+json',
        'User-Agent': 'profile-tech-scanner',
    }
    if os.getenv('GH_TOKEN'):
        headers['Authorization'] = 'Bearer ' + os.environ['GH_TOKEN']
    req = urllib.request.Request('https://api.github.com' + path, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.load(response)


def scan():
    owner = os.getenv('PROFILE_OWNER', 'alviennn')
    langs = collections.Counter()
    tech = collections.Counter()
    page = 1
    manifests = {
        'package.json',
        'composer.json',
        'pubspec.yaml',
        'requirements.txt',
        'pyproject.toml',
        'pom.xml',
        'build.gradle.kts',
        'build.gradle',
    }
    ignored_dirs = ('node_modules', 'vendor', '.venv', 'build', 'dist')

    while True:
        repos = api(f'/users/{owner}/repos?per_page=100&page={page}')
        for repo in repos:
            if (
                repo['fork']
                or repo['archived']
                or repo['name'].lower() == owner.lower()
                or repo['size'] == 0
            ):
                continue
            prefix = '/repos/' + repo['full_name']
            languages = api(prefix + '/languages')
            langs.update(languages.keys())
            found = set()
            branch = urllib.parse.quote(repo['default_branch'], safe='')
            try:
                tree = api(prefix + '/git/trees/' + branch + '?recursive=1')
            except urllib.error.HTTPError:
                continue
            if tree.get('truncated'):
                continue
            for item in tree['tree']:
                path = item['path']
                name = path.split('/')[-1]
                if (
                    item['type'] != 'blob'
                    or name not in manifests
                    or any(part in path.split('/') for part in ignored_dirs)
                ):
                    continue
                try:
                    blob = api(prefix + '/git/blobs/' + item['sha'])
                except urllib.error.HTTPError:
                    continue
                content = base64.b64decode(blob['content']).decode('utf-8', 'replace').lower()
                if name in {'package.json', 'composer.json'}:
                    try:
                        obj = json.loads(content)
                    except ValueError:
                        continue
                    keys = set().union(
                        *(
                            set(obj.get(k, {}))
                            for k in ('dependencies', 'devdependencies', 'require', 'require-dev')
                            if isinstance(obj.get(k), dict)
                        )
                    )
                    found.update(k for k, v in RULES.items() if v in keys)
                else:
                    found.update(
                        k
                        for k, v in RULES.items()
                        if re.search(r'(?<![\w-])' + re.escape(v) + r'(?![\w-])', content)
                    )
            tech.update(found)
        if len(repos) < 100:
            break
        page += 1

    return {
        'languages': [k for k, _ in langs.most_common()],
        'frameworks': [k for k, _ in tech.most_common()],
        'status': 'Synced from public repositories',
    }


def _render_chips(items, start_x, start_y, max_x, accent_fill, empty_title, empty_hint):
    if not items:
        return [
            f'<text x="{start_x}" y="{start_y + 18}" font-size="14" font-weight="600" fill="#E6EDF3">{html.escape(empty_title)}</text>',
            f'<text x="{start_x}" y="{start_y + 40}" font-size="12.5" font-weight="400" fill="#8B949E">{html.escape(empty_hint)}</text>',
        ]

    parts = []
    cx = start_x
    cy = start_y
    row = 0
    max_rows = 3
    chip_h = 28
    gap_x = 8
    gap_y = 10
    shown = 0

    for idx, item in enumerate(items):
        chip_w = max(50, int(len(item) * 7.0) + 30)
        if cx + chip_w > max_x and cx > start_x:
            row += 1
            if row >= max_rows:
                remaining = len(items) - shown
                more_label = f'+{remaining} more'
                more_w = max(68, int(len(more_label) * 7.4) + 22)
                if cx + more_w <= max_x:
                    parts.append(
                        f'<rect x="{cx}" y="{cy}" width="{more_w}" height="{chip_h}" rx="14" fill="#21262D" stroke="#30363D" stroke-width="1"/>'
                        f'<text x="{cx + more_w / 2:.1f}" y="{cy + 18.5}" text-anchor="middle" font-size="12" font-weight="500" fill="#8B949E">{html.escape(more_label)}</text>'
                    )
                break
            cx = start_x
            cy += chip_h + gap_y

        if row == max_rows - 1 and idx < len(items) - 1:
            remaining_after = len(items) - (idx + 1)
            more_label = f'+{remaining_after} more'
            more_w = max(68, int(len(more_label) * 7.4) + 22)
            if cx + chip_w + gap_x + more_w > max_x:
                parts.append(
                    f'<rect x="{cx}" y="{cy}" width="{more_w}" height="{chip_h}" rx="14" fill="#21262D" stroke="#30363D" stroke-width="1"/>'
                    f'<text x="{cx + more_w / 2:.1f}" y="{cy + 18.5}" text-anchor="middle" font-size="12" font-weight="500" fill="#8B949E">{html.escape(more_label)}</text>'
                )
                break

        parts.append(
            f'<rect x="{cx}" y="{cy}" width="{chip_w}" height="{chip_h}" rx="14" fill="#0D1117" stroke="#30363D" stroke-width="1"/>'
            f'<circle cx="{cx + 12}" cy="{cy + 14}" r="3.2" fill="{accent_fill}"/>'
            f'<text x="{cx + 21}" y="{cy + 18.5}" font-size="12.5" font-weight="500" fill="#E6EDF3">{html.escape(item)}</text>'
        )
        cx += chip_w + gap_x
        shown += 1

    return parts


def render(data):
    esc = html.escape
    status = data.get('status', 'Awaiting first scan')
    is_awaiting = status == 'Awaiting first scan'
    empty_title = 'Awaiting first scan' if is_awaiting else 'None detected'
    empty_hint = (
        'Run the GitHub Action to populate languages'
        if is_awaiting
        else 'No matching public repositories found'
    )
    empty_fw_hint = (
        'Run the GitHub Action to populate frameworks'
        if is_awaiting
        else 'No matching frameworks detected'
    )

    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="840" height="278" viewBox="0 0 840 278" fill="none" role="img">',
        '<title>Technologies automatically updated from GitHub repositories</title>',
        '<rect width="840" height="278" rx="16" fill="#0D1117"/>',
        '<g font-family="\'Segoe UI\', -apple-system, BlinkMacSystemFont, \'Helvetica Neue\', Arial, sans-serif">',
        '<text x="16" y="34" font-size="22" font-weight="700" fill="#F0F6FC" letter-spacing="-0.3">Technologies</text>',
        '<text x="16" y="56" font-size="13.5" font-weight="400" fill="#8B949E">Automatically updated from GitHub repositories</text>',
        # Left panel: Languages (with subtle top-right quarter-circle accent echoing System Analysis)
        '<path d="M28 74H386C401.464 74 414 86.536 414 102V226C414 232.627 408.627 238 402 238H28C21.3726 238 16 232.627 16 226V86C16 79.3726 21.3726 74 28 74Z" fill="#161B22" stroke="#30363D" stroke-width="1"/>',
        '<path d="M36 94H46Q50 94 50 98V108H36Z" fill="#FBC63C"/>',
        '<text x="60" y="105" font-size="11.5" font-weight="700" fill="#FBC63C" letter-spacing="0.9">LANGUAGES</text>',
        # Right panel: Frameworks & Libraries (with subtle top-right chamfer echoing QA)
        '<path d="M438 74H796C799.183 74 802.235 75.2643 804.485 77.5147L820.485 93.5147C822.736 95.7652 824 98.8174 824 102V226C824 232.627 818.627 238 812 238H438C431.373 238 426 232.627 426 226V86C426 79.3726 431.373 74 438 74Z" fill="#161B22" stroke="#30363D" stroke-width="1"/>',
        '<rect x="446" y="94" width="14" height="14" rx="7" fill="#D5E3C2"/>',
        '<text x="470" y="105" font-size="11.5" font-weight="700" fill="#D5E3C2" letter-spacing="0.9">FRAMEWORKS &amp; LIBRARIES</text>',
    ]

    parts.extend(
        _render_chips(
            data.get('languages', []),
            start_x=36,
            start_y=124,
            max_x=396,
            accent_fill='#FBC63C',
            empty_title=empty_title,
            empty_hint=empty_hint,
        )
    )
    parts.extend(
        _render_chips(
            data.get('frameworks', []),
            start_x=446,
            start_y=124,
            max_x=806,
            accent_fill='#D5E3C2',
            empty_title=empty_title,
            empty_hint=empty_fw_hint,
        )
    )

    parts.append(
        f'<text x="16" y="264" font-size="12" font-weight="400" fill="#8B949E">Status: {esc(status)}</text>'
    )
    parts.append('</g></svg>')
    return '\n'.join(parts) + '\n'


if __name__ == '__main__':
    data = (
        {'languages': [], 'frameworks': [], 'status': 'Awaiting first scan'}
        if '--preview' in sys.argv
        else scan()
    )
    (ROOT / 'data/technologies.json').write_text(
        json.dumps(data, indent=2) + '\n', encoding='utf-8'
    )
    (ROOT / 'assets/technologies.svg').write_text(render(data), encoding='utf-8')
