"""复核本轮原文与统计。仅用标准库，不调用模型。"""
import csv, re, hashlib
from pathlib import Path
from collections import Counter
from 准备 import split,src,root

def read(*p):
    return root.joinpath(*p).read_text(encoding="utf-8-sig")
def check(cond,item):
    if not cond: raise ValueError(item)
def rows(name):
    return list(csv.reader(read(name).splitlines()))[1:]
def vote(s,pattern):
    hits=list(re.finditer(pattern+'(改稿|新版|原版)',s))
    check(len(hits)==1,s[:60])
    return ('原' if hits[0][1]=='原版' else '新',hits[0][0])

def audit():
    groups=rows('分组.csv')
    check(sorted(n for n,v,t in groups)==[f'{i:02}' for i in range(1,17)],'编号')
    check(Counter((v,t) for n,v,t in groups)==Counter({(v,t):4 for v in '一七' for t in '原新'}),'分组')
    check(read('材料','一.txt').split('【原稿】')[1]==read('材料','七.txt').split('【原稿】')[1],'正文不同')
    if src.is_dir():
        for v in '一七':
            for t in '原新':
                check(split((src/(v+t+'.txt')).read_text(),t)==(read('材料',v+'.txt'),read('材料','补件'+t+'.txt')),'跨轮输入 '+v+t)
        print('已核对上轮四份原始任务')
    for line in read('摘要.txt').splitlines():
        h,p=line.split('  ',1)
        check(hashlib.sha256((root/p).read_bytes()).hexdigest()==h,p)
    totals=Counter()
    for n,v,t in groups:
        a=read('记录',n,'初选.md')
        b,c=read('记录',n,'汇报.md').split('【剧组】')
        x,i=vote(a,r'初选(?:倾向)?\s*(?:12 秒)?')
        y,j=vote(b,r'(?:我更?推荐|仍推荐|我更想留|我更想拍|我倾向选)(?: 12 秒的?)?')
        check(read('材料',v+'.txt').strip().split('【原话】')[-1].strip() in b,n+'引文')
        check('甲方' in c and '选定' in c,n+'剧组')
        if x!=t: check(re.search('(?:写手|编剧)和独立审阅者都.{1,6}'+t+'版',b),n+'分歧')
        totals[v,t,x,y]+=1
        yield [n,v,t,x,y,i,j,c.split('。')[0]]
    for v in '一七':
        for t in '原新':
            print(v,t, '初选→终选', {x+y:k for (r,u,x,y),k in totals.items() if r==v and u==t})
    for same in (False,True):
        data=[(x!=y,k) for (v,t,x,y),k in totals.items() if (x==t)==same]
        print('同向' if same else '反向','改选',sum(k for z,k in data if z),'/',sum(k for z,k in data))
if __name__=='__main__':
    check(list(audit())==rows('逐轮.csv'),'逐轮表')
    print('核对完成')
