"""Create a GitHub release of Redis Object Cache JK with the plugin zip attached.

Usage, from the repository root:

    python tools/make_release.py RELEASE_NOTES.md

The release is tagged with the `Version` header of `redis-cache-jk.php`, on the current
commit, and gets `dist/redis-cache-jk.zip` attached: build it first with
`python tools/build_zip.py`. Before publishing, the script checks
that both version headers agree, that the zip holds that version, and that the commit
has been pushed.

It authenticates with the GitHub login Git Credential Manager stored for `git push`.
The token is only sent to api.github.com and uploads.github.com, and is never printed
or written to disk.
"""
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
import zipfile

REPO = 'abpin/redis-cache-jk'
ZIP = os.path.join('dist', 'redis-cache-jk.zip')


def version_of(text, source):
    match = re.search(r'^\s*\*\s*Version:\s*(\S+)', text, re.MULTILINE)
    if not match:
        sys.exit(f'No Version header in {source}.')
    return match.group(1)


def git(*args):
    return subprocess.run(['git', *args], capture_output=True, text=True, check=True).stdout.strip()


if len(sys.argv) != 2:
    sys.exit(__doc__)

notes_file = sys.argv[1]

tag = version_of(open('redis-cache-jk.php', encoding='utf-8').read(), 'redis-cache-jk.php')
dropin = version_of(open('includes/object-cache.php', encoding='utf-8').read(), 'includes/object-cache.php')
if dropin != tag:
    sys.exit(f'Version mismatch: redis-cache-jk.php has {tag}, includes/object-cache.php has {dropin}.')

if not os.path.exists(ZIP):
    sys.exit(f'{ZIP} not found. Run python tools/build_zip.py first.')
with zipfile.ZipFile(ZIP) as archive:
    zipped = version_of(archive.read('redis-cache-jk/redis-cache-jk.php').decode('utf-8'), ZIP)
if zipped != tag:
    sys.exit(f'{ZIP} holds version {zipped}, not {tag}. Run python tools/build_zip.py again.')

target = git('rev-parse', 'HEAD')
git('fetch', '--quiet', 'origin')
if subprocess.run(['git', 'merge-base', '--is-ancestor', target, 'origin/main']).returncode != 0:
    sys.exit('The current commit is not on origin/main yet. Push it first.')

env = dict(os.environ, GIT_TERMINAL_PROMPT='0', GCM_INTERACTIVE='never')
fill = subprocess.run(
    ['git', 'credential', 'fill'],
    input='protocol=https\nhost=github.com\n\n',
    capture_output=True, text=True, env=env,
)
creds = dict(line.split('=', 1) for line in fill.stdout.splitlines() if '=' in line)
token = creds.get('password')
if fill.returncode != 0 or not token:
    sys.exit('No stored GitHub credential found.')


def call(url, data=None, content_type='application/json', method=None):
    request = urllib.request.Request(url, data=data, method=method)
    request.add_header('Authorization', f'Bearer {token}')
    request.add_header('Accept', 'application/vnd.github+json')
    request.add_header('X-GitHub-Api-Version', '2022-11-28')
    request.add_header('User-Agent', 'redis-cache-jk-release')
    if data is not None:
        request.add_header('Content-Type', content_type)
    try:
        with urllib.request.urlopen(request) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        body = error.read().decode('utf-8', 'replace')
        sys.exit(f'GitHub API error {error.code} on {method or "GET"} {url.split("?")[0]}: {body[:500]}')


release = call(
    f'https://api.github.com/repos/{REPO}/releases',
    json.dumps({
        'tag_name': tag,
        'target_commitish': target,
        'name': f'Redis Object Cache JK {tag}',
        'body': open(notes_file, encoding='utf-8').read(),
        'draft': False,
        'prerelease': False,
        'make_latest': 'true',
    }).encode(),
    method='POST',
)
print(f'release created: {release["html_url"]} (tag {release["tag_name"]} on {target[:7]})')

upload_url = release['upload_url'].split('{')[0] + '?name=redis-cache-jk.zip'
with open(ZIP, 'rb') as handle:
    asset = call(upload_url, handle.read(), content_type='application/zip', method='POST')
print(f'asset uploaded: {asset["name"]}, {asset["size"]} bytes, state {asset["state"]}')
print(f'download: {asset["browser_download_url"]}')
