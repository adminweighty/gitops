"""Update exactly one Kustomize image entry for a GitHub Actions deployment.

The entry is rewritten in place so the rest of the kustomization (comments, patches)
keeps its formatting.
"""
import os
import re
from pathlib import Path
import yaml

environment = os.environ['ENVIRONMENT_NAME']
component = os.environ['COMPONENT']
image = os.environ['IMAGE']
tag = os.environ['IMAGE_TAG']

# component -> (kustomization directory, image name in that kustomization)
TARGETS = {
    'frontend': (Path('environments') / environment, 'rightproperty-frontend'),
    'api': (Path('environments') / environment, 'rightproperty-api'),
    'invoicehuru-api': (Path('invoicehuru') / 'environments' / environment, 'invoicehuru-api'),
    'invoicehuru-admin': (Path('invoicehuru') / 'environments' / environment, 'invoicehuru-admin'),
    'harareafterhours-api': (Path('harareafterhours') / 'environments' / environment, 'harareafterhours-api'),
}

if environment not in {'staging', 'production'} or component not in TARGETS:
    raise SystemExit('Invalid environment or component')
if not re.fullmatch(r'[a-z0-9./_-]+', image) or not re.fullmatch(r'[A-Za-z0-9._-]+', tag):
    raise SystemExit('Invalid image or tag')
directory, image_name = TARGETS[component]
path = directory / 'kustomization.yaml'
if not path.is_file():
    raise SystemExit(f'No kustomization at {path}')

text = path.read_text(encoding='utf-8')
data = yaml.safe_load(text)
if len([e for e in data.get('images', []) if e.get('name') == image_name]) != 1:
    raise SystemExit('Expected exactly one matching image mapping')

entry = re.compile(
    r'(^(?P<indent>[ \t]*)- name: ' + re.escape(image_name) + r'[ \t]*\n)'
    r'(?P<body>(?:(?P=indent)  [^\n]*\n)*)',
    re.MULTILINE,
)
match = entry.search(text)
if not match:
    raise SystemExit('Image mapping is not in the expected block format')
body = match.group('body')
body = re.sub(r'(newName:).*', lambda m: m.group(1) + ' ' + image, body, count=1)
body = re.sub(r'(newTag:).*', lambda m: m.group(1) + ' ' + tag, body, count=1)
text = text[:match.start('body')] + body + text[match.end('body'):]

updated = yaml.safe_load(text)
result = [e for e in updated['images'] if e.get('name') == image_name][0]
if result.get('newName') != image or str(result.get('newTag')) != tag:
    raise SystemExit('Image mapping was not updated')
path.write_text(text, encoding='utf-8')
