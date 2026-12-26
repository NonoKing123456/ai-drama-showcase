import hashlib,os,subprocess
from pathlib import Path
for p in sorted(Path('.').rglob('*')):
 if '.git' in p.parts:continue
 if p.is_symlink():print(p,os.readlink(p))
 elif p.is_file():
  with p.open('rb') as f: print(hashlib.file_digest(f,'sha256').hexdigest(),p)
