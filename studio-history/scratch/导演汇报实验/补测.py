from 任务 import *
dest=Path(tempfile.mkdtemp(prefix='say-'))
rows=[(n,v,r,g) for n,v,count in [('04','七',3),('18','一',3),('01','七',2),('07','一',2)] for r in range(1,count+1) for g in 'AB']
random.Random(2804).shuffle(rows)
assert len(Path('分组.csv').read_text().splitlines())==21
with open('分组.csv','a',encoding='utf-8',newline='') as f:
    w=csv.writer(f)
    for i,row in enumerate(rows,21):
        d=dest/f'{i:02}';d.mkdir()
        w.writerow([d.name,*row])
        n,v,r,g=row
        (d/'任务.txt').write_text(task(n,v,g))
print(dest)
