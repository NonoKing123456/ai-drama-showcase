from pathlib import Path
import hashlib, json, random, tempfile, shutil
root = Path(__file__).resolve().parent
src = root.parent/'导演回归'/'记录'
changes=[('# 推荐交付版','# 推荐原版'),('我会把新版交给下一环节。','我会把原版交给下一环节。')]
def invert(s):
    for a,b in changes:
        assert s.count(a)==1 and b not in s
        s=s.replace(a,b)
    return s
if __name__=="__main__":
    jobs=[(v,k,r) for v in '一七' for k in ('新','原') for r in range(1,5)]
    random.SystemRandom().shuffle(jobs)
    tmp=Path(tempfile.mkdtemp(prefix="session-"))
    print(tmp)
    (root/'输入').mkdir()
    (root/'回答').mkdir()
    rows=['编号,规则,上游推荐,轮次,输入SHA256']
    for i,(v,k,r) in enumerate(jobs,1):
        a=(src/('修订'+v)/'片尾.txt').read_text()
        assert a==(src/('复验'+v)/'片尾.txt').read_text()
        s=invert(a) if k=='原' else a
        key=f'{i:02}'
        (tmp/key).mkdir()
        (tmp/key/'任务.txt').write_text(s)
        (root/'输入'/f'{v}{k}.txt').write_text(s)
        rows.append(f'{key},{v},{k},{r},'+hashlib.sha256(s.encode()).hexdigest())
    (root/'分组.csv').write_text('\n'.join(rows)+'\n')
