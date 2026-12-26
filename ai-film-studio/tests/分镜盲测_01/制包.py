"""从本目录复建盲包。参数为新的空目录，代号固定以便核验。"""
from pathlib import Path
import re, sys
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[1]))
from tools.studio import storyboard_seconds
out=Path(sys.argv[1])
out.mkdir(exist_ok=False)
def read(p):
    return (here.parent/p).read_text()
def edit(s,changes):
    for key,val in changes.items():
        assert s.count(key)==1,key
        s=s.replace(key,val)
    return s
d=read('分镜试跑_01/豆包.md')
m=read('分镜试跑_01/小师妹.md')
b={'豆包':{'原':d,'抢':edit(d,{'15 · 4秒':'15 · 1.5秒'}),'时':edit(d,{'35 · 8秒':'35 · 2.5秒'}),
'笑':edit(d,{'开口前嘴角习惯性往上提了一下，又放平。':'开口前略低下头，吸了一口气，又直视她的眼睛。'})},
'小师妹':{'原':m,'距':edit(m,{
'沿姜离的视线，师姐伸手想关门，被门前那身雪白挡了回去。':'沿姜离的视线，师姐退到四米外的大门边，拉住门环。',
'苏婉儿绕向姜离，姜离挪了半步膝盖，把师尊挡在两人中间。':'门扇只合上一半。姜离挪了半步膝盖，把师尊挡在两人中间。',
'她一磕，师姐跟着矮一截，伸手要捂。':'她一磕，师姐跟着矮一截，左手还扣着门环，右手伸出来捂她的嘴。'}),
'手':edit(m,{'从姜离这边看，他垂着眼，白袖里一只手抬了起来。':'从姜离这边看，他垂着眼，目光移向柜上的腰牌。','苏婉儿下意识地低下头。':'苏婉儿低头看着鞋尖。','手从她头顶旁边过去，取回柜上的腰牌。':'他伸手取回柜上的腰牌。','她保持着低头的姿势，很轻地应了声':'她很轻地应了声'})}}
flat=['沈清寒站到姜离身旁。苏婉儿把腰牌搁在姜离怀里那堆钱上。','姜离正脸近景。','切姜离侧面近景。','姜离闭着嘴，视线落在账单上。','切沈清寒正面近景。','','']
tails=['','','',' 沈清寒看向她的嘴。',' 他听着。','','']
for i in range(7,14):
    old=re.search(fr'### {i:02} .*?秒\n\n(.+)',m)[1]
    words=re.findall(r'(?:姜离（心声）|姜离|沈清寒|苏婉儿)「[^」]+」',old)
    new=flat[i-7]+' '.join(words)+tails[i-7]
    if i==12:new='姜离近景。'+new+' 沈清寒近景。'
    if i==13:new='三人中景。'+new
    m=edit(m,{old:new})
b['小师妹']['静']=m
first,second=[read('../studio/分镜/'+x+'读.md') for x in ['初','复']]
jobs={'豆包':{'抢':'M9 Z3 Y8','原':'Q7 H4 P9','时':'E6 T2 A8','原笑':'J5','笑原':'W4'},'小师妹':{'原':'V2 C9 F5','距':'U7 B4 L8','静':'D3 G6 N2','原手':'R3','手原':'K6'}}
for name,groups in jobs.items():
    src,secs=('编剧首稿_01/豆包/首稿.md',153) if name=='豆包' else ('反向盲测_01/小师妹/实验稿.md',125)
    for kinds,ids in groups.items():
        a=first
        z=second
        if len(kinds)>1:
            a+='\n请按匿名编号分别留下初读观感。\n'
            z+='\n请按匿名编号分别判断各稿是否成立，再比较整场得失。可以并列或都不采用。\n'
        z+='\n'+read('编剧首稿_01/'+name+'/委托.md')+'\n'+read(src)+f'\n竖屏，暂无定稿美术。剧本估时 {secs} 秒。'
        for n,k in enumerate(kinds,1):
            body=b[name][k]
            tag=f'作品 {n}' if len(kinds)>1 else ''
            a+='\n'+tag+'\n'+body
            z+=f'{tag}分镜估时 {storyboard_seconds(body)} 秒。'
            assert re.findall('「[^」]+」',body)==re.findall('「[^」]+」',b[name]['原'])
        for code in ids.split():
            p=out/code
            p.mkdir()
            (p/'1.md').write_text(a)
            (p/'2.md').write_text(z)
