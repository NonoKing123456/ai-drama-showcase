from pathlib import Path
import csv,shutil,sys
temp=Path(sys.argv[1])
rows=list(csv.reader(open("分组.csv")))[1:]
for n,v,t in rows:
    sub=temp/n
    assert (sub/'任务.txt').read_bytes()==Path('材料',v+'.txt').read_bytes()
    assert (sub/'初选.md').stat().st_size>30
for n,v,t in rows:
    d=Path('记录',n)
    d.mkdir(parents=True)
    shutil.copyfile(temp/n/'初选.md',d/'初选.md')
for n,v,t in rows:
    shutil.copyfile(Path('材料','补件'+t+'.txt'),temp/n/'补件.txt')
