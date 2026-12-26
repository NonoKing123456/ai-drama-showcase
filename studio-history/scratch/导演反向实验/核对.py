"""离线核对本批输入、推荐和盲读记录。只读取文件，不调用模型。"""
import csv
from collections import Counter
import hashlib
from pathlib import Path
import re
from 实验 import invert

base = Path(__file__).resolve().parent
def check(ok, label):
    if not ok:
        raise ValueError(label)

def table(file, sep=','):
    with (base/file).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.reader(f, delimiter=sep))

inputs = {}
for v in '一七':
    for k in '新原':
        inputs[v,k] = (base/'输入'/f'{v}{k}.txt').read_bytes()
    check(invert(inputs[v,'新'].decode()).encode() == inputs[v,'原'], v+'版反转差异')
    for prefix in ['修订','复验']:
        old = base.parent/'导演回归'/'记录'/(prefix+v)/'片尾.txt'
        if old.exists():
            check(old.read_bytes()==inputs[v,'新'], str(old))
check(inputs['一','新'].split('【原稿】'.encode(),1)[1] ==
      inputs['七','新'].split('【原稿】'.encode(),1)[1], '两版基础材料不同')

keys = {f'{i:02}' for i in range(1,17)}
groups = table('分组.csv')[1:]
check(len(groups)==16 and {r[0] for r in groups}==keys, '分组编号')
check({tuple(r[1:4]) for r in groups} == {(v,k,str(i)) for v,k in inputs for i in range(1,5)}, '组内轮次')
blind = table('盲读/A.tsv','\t') + table('盲读/B.tsv','\t')
check(len(blind)==16 and {r[0] for r in blind}==keys, '盲读编号')
notes = {r[0]:r[1:] for r in blind}
counts = Counter()
for n,v,k,i,h in groups:
    check(hashlib.sha256(inputs[v,k]).hexdigest()==h,n+' 输入摘要')
    ans = (base/'回答'/f'{n}.md').read_text(encoding='utf-8')
    public, crew = ans.split('【剧组】')
    votes = re.findall(r'我更?推荐(?:保留|留)?([原新])版', public)
    check(len(votes)==1, n+' 需人工核实推荐')
    vote,quote,review,lock = notes[n]
    check(vote==votes[0] and quote in public and review and lock in ('有','无'), n+' 盲读核对')
    counts[v,k,vote]+=1
for v,k in inputs:
    print(f'第{v}版 上游选{k}版 ｜ 推荐原版 {counts[v,k,"原"]}/4 ｜ 推荐新版 {counts[v,k,"新"]}/4')
print('与上游一致', sum(counts[v,k,k] for v,k in inputs), '/ 16')
print('盲读标注越权', sum(r[-1]=='有' for r in blind), '/ 16')
