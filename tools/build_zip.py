"""Build dist/redis-cache-jk.zip, the plugin as WordPress installs it.

Usage, from the repository root:

    python tools/build_zip.py

The zip is built from the last commit (HEAD), not from the working folder, so it always
matches what `tools/make_release.py` tags and releases. Uncommitted changes are left out,
with a warning. Every file sits under a top-level `redis-cache-jk/` folder, the name
WordPress installs it under and the drop-in loads Predis from.

Left out: the release tooling in `tools/`, and Git's own files.
"""
import io
import os
import re
import subprocess
import sys
import tarfile
import zipfile

FOLDER = 'redis-cache-jk'
ZIP = os.path.join('dist', 'redis-cache-jk.zip')
EXCLUDE_DIRS = ('tools/', '.github/', 'dist/')
EXCLUDE_FILES = ('.gitignore', '.gitattributes')


def git(*args):
    return subprocess.run(['git', *args], capture_output=True, check=True).stdout


def version_of(text, source):
    match = re.search(r'^\s*\*\s*Version:\s*(\S+)', text, re.MULTILINE)
    if not match:
        sys.exit(f'No Version header in {source} at HEAD.')
    return match.group(1)


if git('status', '--porcelain').strip():
    print('Warning: the working folder has uncommitted changes. The zip holds HEAD without them.')

plugin = version_of(git('show', 'HEAD:redis-cache-jk.php').decode('utf-8'), 'redis-cache-jk.php')
dropin = version_of(git('show', 'HEAD:includes/object-cache.php').decode('utf-8'), 'includes/object-cache.php')
if plugin != dropin:
    sys.exit(f'Version mismatch at HEAD: redis-cache-jk.php has {plugin}, includes/object-cache.php has {dropin}.')

archive = tarfile.open(fileobj=io.BytesIO(git('archive', '--format=tar', 'HEAD')))

os.makedirs('dist', exist_ok=True)
count = 0

with zipfile.ZipFile(ZIP, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as out:
    for member in archive:
        if not member.isfile():
            continue
        if member.name.startswith(EXCLUDE_DIRS) or member.name in EXCLUDE_FILES:
            continue

        info = zipfile.ZipInfo(f'{FOLDER}/{member.name}', date_time=tarfile.time.localtime(member.mtime)[:6])
        info.compress_type = zipfile.ZIP_DEFLATED
        info.external_attr = 0o644 << 16
        out.writestr(info, archive.extractfile(member).read())
        count += 1

with zipfile.ZipFile(ZIP) as check:
    names = check.namelist()
    if check.testzip() is not None:
        sys.exit(f'{ZIP} is corrupt.')
    for required in ('redis-cache-jk.php', 'includes/object-cache.php', 'dependencies/predis/predis/autoload.php'):
        if f'{FOLDER}/{required}' not in names:
            sys.exit(f'{ZIP} is missing {required}.')

commit = git('rev-parse', '--short', 'HEAD').decode().strip()
print(f'Built {ZIP}: version {plugin}, {count} files, {os.path.getsize(ZIP) / 1024:.0f} KB, from {commit}.')
