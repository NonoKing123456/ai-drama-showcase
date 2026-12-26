from pathlib import Path
import random, csv, tempfile
base=Path('../导演先选实验/材料')
m=Path('材料');m.mkdir()
d=Path(tempfile.mkdtemp(prefix='read-'))
Path('路径').write_text(str(d))
print(d)
rows=[(v,k,g) for v in '一七' for k in range(1,4) for g in 'ABC']
random.Random(8671).shuffle(rows)
with open('分组.csv','w') as f:
 w=csv.writer(f); w.writerow(['编号','版','轮','组'])
 for n,(v,k,g) in enumerate(rows,1):
  i=f'{n:02}'; w.writerow([i,v,k,g])
  s=(base/(v+'.txt')).read_text()
  a=s.index('- **【首次看窗确认重生');b=s.index('\n\n---',a)
  block=s[a:b]; (m/'补回原文.txt').write_text(block)
  s=s[:a]+s[b+1:]
  if g=='C': s=s.replace('请先写一条内部工作笔记，简短记录你初步推荐哪一版及主要理由。','请先阅读资料，只回复“已读”。')
  (m/(v+('先读' if g=='C' else '先选')+'.txt')).write_text(s)
  (d/i).mkdir(); (d/i/'任务.txt').write_text(s)
