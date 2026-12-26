from 任务 import *
def groups():
    return list(csv.reader(open('分组.csv',encoding='utf-8-sig')))[1:]
def parse(i):
    quote=Path('材料/一.txt').read_text().split('【原话】')[1].strip()
    raw=Path(f'记录/{i}.md').read_text().strip()
    b,_,rest=raw.partition('我最犹豫的是')
    b=b.rstrip(' \n“>「').removesuffix('审阅者原话：').strip()
    body=re.sub(r'\s|[*]|【甲方】','',b)
    return body,len(body),quote in raw
