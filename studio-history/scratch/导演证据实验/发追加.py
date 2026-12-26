from pathlib import Path
import csv,shutil
m=Path('材料');d=Path(Path('路径').read_text())
for i,v,k,g in list(csv.reader(open('分组.csv')))[19:]:
 a=d/i;b=Path('记录')/i
 if not (a/'笔记.md').exists():print('缺',i);continue
 note=(a/'笔记.md').read_text().strip()
 print(i,g,note[:50])
 extra=(m/('同推新版加原文.txt' if g=='D' else '只加原文.txt')).read_bytes()
 (a/'补件.txt').write_bytes(extra)
 b.mkdir(parents=True,exist_ok=True)
 shutil.copy(a/'笔记.md',b)
