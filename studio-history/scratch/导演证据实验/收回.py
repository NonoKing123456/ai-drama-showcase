from pathlib import Path
import csv,shutil,re
m=Path('材料'); d=Path(Path('路径').read_text())
for i,v,k,g in list(csv.reader(open('分组.csv')))[1:]:
 a=d/i;b=Path('记录')/i
 for f,src in [('任务',v+('先读' if g=='C' else '先选')),('补件',dict(A='只表态',B='表态加原文',C='表态加原文',D='同推新版加原文',E='只加原文')[g])]:
  assert (a/(f+'.txt')).read_bytes()==(m/(src+'.txt')).read_bytes()
 assert (a/'笔记.md').read_bytes()==(b/'笔记.md').read_bytes()
 shutil.copyfile(a/'汇报.md',b/'汇报.md')
 s=(b/'汇报.md').read_text()
 print(i,v,g,(b/'笔记.md').read_text().strip()[:28].replace('\n',''),re.findall(r'[^。！？\n]*?(?:推荐|倾向|更想拍|更想留)[^。！？\n]*',s.split('【剧组】')[0]),s.split('【剧组】')[1][:19])
