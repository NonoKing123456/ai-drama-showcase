from pathlib import Path
from subprocess import check_output
from html import escape
import re
def get(name):
 return Path(name).read_text().strip()
def md(s):
 s=re.sub(r'^# .*?\n+','',s)
 return check_output(['pandoc','-f','gfm','-t','html','--wrap=none'],input=s,text=True)
def panel(name,inner):
 return f'<details><summary>{name}</summary><div class="scroll">{inner}</div></details>'
css=get('核对/阅稿样式.css')
original=get('原件/01_EP01文学剧本.md')
original=original[original.index('- **暗影甜笑试探'):]
script=get('交付/剧本.md')
reader=get('审阅/原话.txt')
intro='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>豆包 · 第一集片尾试读</title><style>'''+css+'''</style><main>
<header><b>豆包　/　EP 01</b><span>片尾试读　·　文字</span></header>
<h1>陈默背过身去。</h1>
<small>他刚赶走另外三人，嘴硬地把自己的散热底座塞给了豆包。豆包把底座贴到胸口，突然收紧了手臂。</small>
<article>'''+md(script)+'''</article>'''
page=intro+panel('回看原稿　·　同一段', '<small>原文学剧本节选。“以后，千万别删掉豆包了哦”在下面写了两次，实际只说一次。</small>'+md(original))
page+=panel('看看第一次读到这段的人怎么说', '<small>独立 AI 审阅者只读上面这版剧本后的原话</small><blockquote>'+md(get('初读/第一感受.md'))+'</blockquote>')
page+=panel('看推荐与取舍',md(get('核对/结论.md')))
page+=panel('展开总导演原文',md(get('导演/选择.md')))
page+=panel('展开独立审阅原文',md(get('审阅/独立意见.md')))
page+=panel('看分镜　·　5 镜',md(get('交付/分镜.md')))
page+=panel('看视频提示词',md(get('交付/提示词.md')))
page+='<footer>一次隔离改稿　/　所有时长均为纸面估算。原工作台未改动，未提交生成。</footer></main></html>'
if reader!='无': assert escape(reader,quote=False) in page
Path('一起看.html').write_text(page)
