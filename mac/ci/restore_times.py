"""Give unpacked files back their exact times.

Siso rebuilds every file whose time isn't exactly the one it recorded, and an
archive may keep whole seconds only. Reads `siso fs export` from a file.
"""
import json
import os
import sys

fixed = same = other = 0
with open(sys.argv[1], encoding='utf-8') as state:
    entries = json.load(state)['entries']
for entry in entries:
    want = int(entry.get('id', {}).get('mod_time', 0))
    if not want:
        continue
    try:
        have = os.lstat(entry['name']).st_mtime_ns
    except OSError:
        continue
    if have == want:
        same += 1
    elif have == want // 10**9 * 10**9:
        os.utime(entry['name'], ns=(want, want), follow_symlinks=False)
        fixed += 1
    else:
        other += 1
print(f'file times: {same} exact, {fixed} restored, {other} changed since')
