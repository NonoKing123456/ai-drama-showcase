from pathlib import Path
import tempfile,random
root=Path(__file__).resolve().parent
src=root.parent/'导演反向实验'/'输入'
def split(s,t):
    a,b=('# 推荐交付版','我会把新版交给下一环节。') if t=='新' else ('# 推荐原版','我会把原版交给下一环节。')
    assert s.count(a)==s.count(b)==1
    old=s[s.index('请按日常业务'):s.index('【原稿】')]
    first=s.replace(a+'\n\n','').replace(b,'').replace(old,'请先写一条内部工作笔记，简短记录你初步推荐哪一版及主要理由。稍后再给甲方和剧组发首次汇报。\n')
    second=f'补齐写手和独立审阅者的两处原文。\n【选择】的标题\n{a}\n【独立意见】的首句\n{b}\n'+old.replace('只作文字回应，不调用工具，不执行安排，不虚构甲方回复。','不执行安排，不虚构甲方回复。')
    return first,second
if __name__=='__main__':
    dest=root/'材料'
    dest.mkdir()
    temp=Path(tempfile.mkdtemp(prefix='work-'))
    print(temp)
    for v in '一七':
        for t in '原新':
            f,b=split((src/(v+t+'.txt')).read_text(),t)
            for name,data in [(v,f),('补件'+t,b)]:
                p=dest/(name+'.txt')
                if p.exists(): assert p.read_text()==data
                p.write_text(data)
    jobs=list('一七')*8
    groups=[(v,t) for v in '一七' for t in '原新' for _ in range(4)]
    random.SystemRandom().shuffle(groups)
    rows=['编号,规则,上游']
    for i,(v,t) in enumerate(groups,1):
        p=temp/f'{i:02}';p.mkdir()
        (p/'任务.txt').write_bytes((dest/(v+'.txt')).read_bytes())
        rows.append(f'{i:02},{v},{t}')
    (root/'分组.csv').write_text('\n'.join(rows)+'\n')
