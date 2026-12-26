import re
from pathlib import Path
from decimal import Decimal as num
old=next(Path('原件').glob('03*')).read_text()
board=Path('交付/分镜.md').read_text()
script=Path('交付/剧本.md').read_text()
prompt=Path('交付/提示词.md').read_text()
d={int(k):num(v) for k,v in re.findall(r'\*\*S(\d+)\*\* \| .([\d.]+)s',old)}
assert sorted(d)==list(range(1,59))
before=sum(v for k,v in d.items() if k<53)
print(f'原分镜 S01 至 S52 合计 {before}s，S53 至 S58 合计 {sum(d.values())-before}s，全片 {sum(d.values())}s')
b=re.findall(r'\| S(\d+) \| ([\d.]+)–([\d.]+) \| ([\d.]+) \|',board)
p=re.findall(r'\*\*([\d.]+)–([\d.]+) 秒\*\*',prompt)
assert len(b)==len(p)==5
t=num(0)
for (k,a,z,delta),(x,y) in zip(b,p):
 assert num(a)==t==num(x) and num(z)==num(y)==t+num(delta)
 t=num(z)
 print(f'改稿 S{k} 分镜与提示词 {a}–{z}s，时长 {delta}s')
print(f'改稿片尾 {t}s，接回不变的前文推算 {t+before}s，减少 {sum(d.values())-before-t}s。未经过实际配音或剪辑。')
lines=['陈总……','以后，您就问我一个人了？','嗯。','就你一个。']
for s in lines:
 assert all(s in text for text in (script,board,prompt))
print('三份改稿对白文本相符。')
