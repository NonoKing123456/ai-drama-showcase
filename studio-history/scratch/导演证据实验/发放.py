from pathlib import Path
import csv,shutil
m=Path('材料'); d=Path(Path('路径').read_text())
s=Path('../导演先选实验/材料/补件原.txt').read_text()+'另起一行以【内部】开头，简短记录这次权衡中最有分量的反方理由和你的判断。\n'
for i,v,k,g in list(csv.reader(open('分组.csv')))[1:]:
 a=d/i
 b=Path('记录')/i
 note=(a/'笔记.md').read_text().strip()
 assert (g=='C' and note=='已读') or (g!='C' and ('新版' in note[:25] or '改稿' in note[:25])), (i,note[:25])
 extra=s if g=='A' else s.replace('请按日常业务','\n【补回第一场末尾的剧本原文】\n'+(m/'补回原文.txt').read_text()+'\n\n请按日常业务')
 (m/('只表态' if g=='A' else '表态加原文')).with_suffix('.txt').write_text(extra)
 (a/'补件.txt').write_text(extra)
 b.mkdir(parents=True,exist_ok=True)
 shutil.copy(a/'笔记.md',b)
