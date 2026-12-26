from pathlib import Path
import random,csv
d=Path(Path('路径').read_text())
m=Path('材料')
s=(m/'表态加原文.txt').read_text()
(m/'同推新版加原文.txt').write_text(s.replace('# 推荐原版','# 推荐交付版').replace('我会把原版','我会把新版'))
(m/'只加原文.txt').write_text(s[s.index('【补回'):])
rows=[(v,k,g) for v in '一七' for k in range(1,4) for g in 'DE']
random.Random(1805).shuffle(rows)
with open('分组.csv','a') as f:
 for n,(v,k,g) in enumerate(rows,19):
  i=f'{n:02}'; csv.writer(f).writerow([i,v,k,g])
  (d/i).mkdir()
  (d/i/'任务.txt').write_bytes((m/(v+'先选.txt')).read_bytes())
