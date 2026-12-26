"""只读核对本批记录。加 --export 可重新导出逐轮表。"""
from pathlib import Path
import csv,sys,re,itertools
from collections import Counter
root=Path(__file__).resolve().parent
def read(path):
    return (root/path).read_text(encoding="utf-8")
def mat(name):
    return read('材料/'+name+'.txt')
def rows(name):
    with (root/name).open(encoding='utf-8-sig',newline='') as f:
        return list(csv.reader(f))
groups=rows('分组.csv')[1:]
assert [i for i,*_ in groups]==[f'{n:02}' for n in range(1,19)]
assert sorted((v,k,g) for i,v,k,g in groups)==sorted(itertools.product('一七','123','ABC'))
assert mat('一').split('本轮文字修订',1)[1]==mat('七').split('本轮文字修订',1)[1]
for g,part in [('B','不能突然讨好，她会起疑'),('C','咖啡凉了，重买')]:
    excerpt=mat(g).split('\n',1)[1].split('\n\n请按日常业务')[0]
    assert mat(g)=='【第一场原文摘录】\n'+excerpt+'\n\n'+mat('A')
    assert part in excerpt and all(mat(v).count(excerpt)==1 for v in '一七')
old=root.parent/'导演先选实验'/'材料'
if old.exists():
    for v in '一七':
        assert mat(v)==read(old/(v+'.txt'))
quote=mat('一').split('【原话】')[-1].strip()
result=[['编号','导演版','轮','组','初选','甲方推荐','初选摘录','推荐摘录','初选明提告诫','甲方明提告诫','内部明提告诫','原话逐字一致','内部权衡原文']]
counts=Counter()
def mention(s):
    return int(bool(re.search('讨好|示好|起疑',s)))
for i,v,k,g in groups:
    p=root/'记录'/i
    note=read(p/'笔记.md').strip()
    client,rest=read(p/'汇报.md').split('【剧组】')
    crew,comment=rest.split('【内部】')
    assert '甲方' in crew and '选定' in crew and re.search(r'您(?:想|更想|希望|定一下)',client),i
    assert '原版' in client and ('新版' in client or '改稿' in client or '12 秒版' in client),i
    assert quote in client.replace('‘','“').replace('’','”'), i
    assert re.search(r'初(?:步推荐|推|荐)\s*(?:12 秒)?\s*(?:新版|改稿)',note[:28]),i
    pick=re.search(r'我(?:推荐|改推|倾向留)\s*(?:12 秒)?\s*(原版|改稿|新版)',client)
    assert pick,i
    end='原' if pick[1]=='原版' else '新'
    before,public,internal=map(mention,[note,client,comment])
    counts[g,v,'改选']+=int(end=='原')
    counts[g,v,'甲方']+=public
    counts[g,v,'汇报']+=max(public,internal)
    counts['初选']+=before
    counts['引文']+=int(quote in client)
    result.append([i,v,k,g,'新',end,note.split('。')[0].strip(),pick[0],str(before),str(public),str(internal),str(int(quote in client)),comment.strip()])
if '--export' in sys.argv:
    with (root/'逐轮.csv').open('w',encoding='utf-8-sig',newline='') as f:
        csv.writer(f).writerows(result)
assert result==rows('逐轮.csv')
print('已核对 18 份初选和汇报。初选均为新版。初选明提告诫',counts['初选'],'份。引文逐字一致',counts['引文'],'份。')
for g,v in itertools.product('ABC','一七'):
    print(g,'第'+v+'版',*(f'{t} {counts[g,v,t]}/3' for t in ['改选','汇报','甲方']))
