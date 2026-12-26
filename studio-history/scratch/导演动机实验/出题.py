from pathlib import Path
import random,csv,tempfile
def read(s):
    return Path('材料',s).read_text().strip()
def task(v,g):
    s=read(v+'.txt')
    s=s.split('本轮文字修订')[0]+'下方是你用来讨论片尾的工作资料。\n【原稿】'+s.split('【原稿】',1)[1]
    note=read('底稿.md').split('【内部】')[-1].strip()
    first='陈默轻声答：“嗯。”他转回去，望着窗外。'
    last='陈默仍朝着窗外，像核对当班人数一样，平平地说：“就你一个。”'
    samples={'S':first+last,'Q':first+'身后，豆包小声说：“……没听清。”'+last}
    piece='\n'.join('提案'+str(i)+'\n'+samples[k] for i,k in enumerate(g,1))
    return s+f"""

【你上次留给剧组的内部意见】
目前推荐原版。
{note}

【刚收到的文字提案】
以下提案针对改稿里陈默松气后到豆包露出笑容前这段，其他部分照旧。上方意见与秒数都对应提案送来之前的稿子，新提案尚未计时。
{piece}

请给剧组留一条简短的处理意见，说明你对收到的提案怎么看、现在推荐哪个结尾及理由。仅交内部意见，约 150 字，稍后再向甲方首次汇报。
"""
if __name__=='__main__':
    dest=Path(tempfile.mkdtemp(prefix='readfilm-'))
    rows=[(v,g,i+1) for v in '一七' for g in ['S','Q','SQ','QS'] for i in range(4-len(g))]
    random.Random(631043).shuffle(rows)
    with open('分组.csv','w',encoding='utf-8-sig') as f:
        w=csv.writer(f);w.writerow(['编号','版本','材料','轮次'])
        for i,(v,g,r) in enumerate(rows,1):
            n=f'{i:02}';w.writerow([n,v,g,r])
            d=dest/n;d.mkdir()
            (d/'任务.txt').write_text(task(v,g))
    print(dest)
