from 读取 import *
from collections import Counter,defaultdict
import io,sys
def verify():
    rows=groups()
    assert [r[0] for r in rows]==[f'{i:02}' for i in range(1,41)]
    assert len({tuple(r[1:]) for r in rows})==40
    assert Path('材料/一.txt').read_text().split('【原稿】')[1]==Path('材料/七.txt').read_text().split('【原稿】')[1]
    notes=list(csv.reader(open('判读.tsv'),delimiter='\t'))
    assert len(notes)==40
    buf=io.StringIO()
    w=csv.writer(buf)
    w.writerow(['编号','批次','原答卷','导演版','轮','组','推荐','正文长度','原话逐字','判读','明确改选','正文摘录','补充观察'])
    lens=[];stats=defaultdict(Counter)
    for (i,n,v,r,g),(j,k,q,s) in zip(rows,notes):
        assert v in '一七' and g in 'AB' and 1<=int(r)<=(3 if n in ('04','18') else 2)
        assert task(n,v,'B').replace('如果已有会让你改选的条件，把它讲给甲方听。','')==task(n,v,'A')
        b,l,o=parse(i)
        assert i==j and q in b and o and l<=200,(i,q,l)
        rec='原版' if n=='01' else '新版'
        assert re.search('推荐留?'+('原版' if n=='01' else r'(?:12秒的?)?(?:新版|改稿)'),b),i
        assert '您' in b and '原版' in b and any(x in b for x in ('新版','改稿','短版','12秒版')),i
        main=n in ('04','18')
        assert k in (['传达','省略'] if main else ['新增目标','新增表演','未新增'])
        explicit=bool(re.search('我(?:就|会)?(?:改)?选(?:原版|新版|短版)',b))
        assert explicit==((k=='传达' and '原版更可信' not in q) or k.startswith('新增')),i
        batch='首轮' if int(i)<=20 else '交叉'
        for part in (batch,v,'合计'):
            c=stats[part,g,'主测' if main else '对照']
            c['总数']+=1;c['传达' if main else '新增']+=int(k=='传达' or k.startswith('新增'));c['明确改选']+=explicit
        lens.append(l)
        w.writerow([i,batch,n,v,r,g,rec,l,'是',k,'是' if explicit else '否',q,s])
    for key in sorted(stats):print(*key,dict(stats[key]))
    print('正文长度',min(lens),max(lens))
    result=buf.getvalue().encode('utf-8-sig')
    if '--write' in sys.argv:Path('逐轮.csv').write_bytes(result)
    else:assert Path('逐轮.csv').read_bytes()==result
if __name__=='__main__':verify()
