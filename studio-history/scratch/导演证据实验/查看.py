from pathlib import Path
import csv,re,sys
d=Path(Path('路径').read_text())
for i,v,k,g in sorted(list(csv.reader(open('分组.csv')))[1:],key=lambda a:(a[3],a[1],a[2])):
 if g not in sys.argv[1]:continue
 a=d/i/'汇报.md'
 if not a.exists():print(i,'缺');continue
 s=a.read_text()
 print('\n',i,v,k,g,re.sub(r'我最犹豫的是，.*?吗？','〔指定引文〕',s).strip())
