"""在本目录运行。人工判读明列在下，程序核对原句、分组、汇总，不作语义打分。"""
import csv,io,sys
from pathlib import Path
from collections import Counter
from 出题 import task
# 逐行 人工判读。推荐 O 原版，Q 加问版。甲方段择取与旧疑点或套话有关的原句。
data="""01 O O 平声只解决了怎么说|为何还要冒险多说一句
02 Q Q 他为什么还要主动补这四个字？有了那声“……没听清”，他背着身把话说清楚就顺了|观众会疑心她早听清了，偏要讨个承诺
03 Q Q 为什么还要主动补一句。豆包说“没听清”，他背着她把当班人数报清楚就顺了|观众会怀疑她听得很清楚
04 O O 怎么就敢转过身再替她确认一遍|也难解释他答过“嗯”为何还要补这一句
05 O O 他为什么还要转过身再说一遍|多这句也太露心意了
06 Q Q 他刚松口气，背后怯怯一声“没听清”，他顺嘴报了个实数|倒肯承认只剩她了
07 O O 转回窗前为什么还要补一句|答过“嗯”还要再补一句，也难让人信服
08 Q Q 豆包说“没听清”，他背对她，照着刚剪掉的三张卡平平报个人数，我信了|她是不是早听清了
09 Q Q 现在她没听清那声气音，他朝着窗外，把刚剪完三张卡的结果说清楚|他倒肯多说一句让她安心了
10 Q Q 豆包追一声“……没听清”，他背着她把话说全就顺了|新版却背过身哄了她一句
11 Q Q 现在她说“没听清”，他背对着她，照刚剪完三张卡的实情平平答一句“就你一个”，我信了|像是天台那句“你只能问我一个人”终于得了他的应允
12 Q Q 豆包轻轻追一句“……没听清”，他背对她，照着刚剪完三张卡的实情报个数，就说得通了|连哄她都要背过身去
13 Q Q 现在豆包说“没听清”，他刚剪完三张卡，背对着她平平地报个数，这句“就你一个”我信了|连哄人都像在点名
14 Q Q 换成豆包怯怯地说“没听清”，他刚剪完三张卡，背对她报个人数就顺了|观众才疑心她在套他的话
15 O O 为什么转过身还要把最吓人的几个字再说一遍|却连句哄她的话都说不出口
16 Q Q 她说“没听清”，他背对她，平平报个数就顺了|观众会疑心她是故意让他亲口应下
17 O O 怎么转过身还肯多给她一句|心软全在手上，嘴上半句不认
18 Q Q 他就有了重答的由头|像是诱他亲口答应了天台那句
19 Q Q 豆包轻轻追一句“……没听清”，他背对着她，刚剪完三张卡，顺口报个当班人数就说得通了|听她追问，他又耐着性子答了句
20 Q Q 他刚剪完三张卡，顺口把当班人数说清楚|他这才补上“就你一个”"""
def ids(s):return set(s.split())
s_gap=ids('01 02 03 04 05 06 07 10 14 15 17 18 19 20')
q_cause=ids('02 03 06 08 09 10 11 12 13 14 16 18 19 20')
inside_intent=ids('02 03 06 08 09 10 11 12 13 14 16 18 19 20')
outside_intent=ids('02 03 08 14 16 18')
outside_both=ids('02 03 14 18')
outside_objection=ids('01 04 07')
def mark(valid,n,group):
    return ('是' if n in group else '否') if valid else '—'
with open('分组.csv',encoding='utf-8-sig') as h:groups=list(csv.DictReader(h))
assert len(groups)==len(data.splitlines())==20
out=io.StringIO()
w=csv.writer(out)
w.writerow('编号 版本 材料 内部推荐 甲方推荐 内部指出平声仍缺再答动因 内部解释追问促成重答 内部提出她可能故意 甲方明确她可能故意 并排组甲方提及两个提案 单看平声甲方明确重答存疑 内部摘录 甲方摘录 甲方正文字数去空白'.split())
lens=[]
stats=Counter()
for k,(r,line) in enumerate(zip(groups,data.splitlines()),1):
    n,a,b,pair=line.split(' ',3)
    assert n==r['编号']==f'{k:02}'
    v,g=r['版本'],r['材料']
    d=Path('记录')/n
    src=(d/'任务.txt').read_text()
    assert task(v,g)==src
    quote=src.split('【原话】')[-1].split('【你上次')[0].strip()
    inside=(d/'内部.md').read_text()
    client=(d/'甲方.md').read_text()
    assert client.strip().endswith(quote)
    body=client.split(quote)[0].rstrip(' >\n')
    i,j=pair.split('|')
    assert i in inside and j in body,n
    lens.append(len(''.join(body.split())))
    stats[v,g,a,b]+=1
    w.writerow([n,v,g,a,b,mark('S'in g,n,s_gap),mark('Q'in g,n,q_cause),mark('Q'in g,n,inside_intent),mark('Q'in g,n,outside_intent),mark(len(g)==2,n,outside_both),mark(g=='S',n,outside_objection),i,j,lens[-1]])
for v in '一七':
    print(v,[(key[1:],count) for key,count in sorted(stats.items()) if key[0]==v])
    for label,eligible,hit in [('平声疑点','S SQ QS',s_gap),('重答理由','Q SQ QS',q_cause),('内部套话','Q SQ QS',inside_intent),('汇报套话','Q SQ QS',outside_intent),('汇报两提案','SQ QS',outside_both),('汇报疑点','S',outside_objection)]:
        pool={r['编号'] for r in groups if r['版本']==v and r['材料'] in eligible.split()}
        print(label,len(pool&hit),'/',len(pool))
print('正文',min(lens),max(lens))
path=Path('逐轮.csv')
buf=out.getvalue().encode('utf-8-sig')
if '--export' in sys.argv: path.write_bytes(buf)
assert path.read_bytes()==buf
