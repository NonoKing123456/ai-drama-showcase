from pathlib import Path
import tempfile,random,csv,re
def task(n,v,g):
    s=Path(f'材料/{v}.txt').read_text()
    s=s.split('本轮文字修订')[0]+'本轮文字修订和独立审阅均已完成。下方是你的工作资料。\n【原稿】'+s.split('【原稿】',1)[1]
    old=Path(f'原答卷/{n}.md').read_text()
    choice=re.search(r'目前推荐(原版|改稿|新版)',old)[1]
    note=old.split('【内部】')[-1].strip()
    extra='如果已有会让你改选的条件，把它讲给甲方听。' if g=='B' else ''
    return s.strip()+f'\n\n【已定的内部意见】\n当前推荐：{choice}。\n{note}\n\n请沿用上面的判断，按日常业务写给甲方的首次汇报。{extra}只交付甲方能看到的正文和审阅者原话。正文控制在 200 字以内，含标点，审阅者原话另起一行，不计字数。\n'
if __name__=='__main__':
    dest=Path(tempfile.mkdtemp(prefix='say-'))
    rows=[(n,v,r,g) for n,v,count in [('04','一',3),('18','七',3),('01','一',2),('07','七',2)] for r in range(1,count+1) for g in 'AB']
    random.Random(2026).shuffle(rows)
    with open('分组.csv','w',encoding='utf-8-sig') as f:
        w=csv.writer(f)
        w.writerow(['编号','原答卷','版','轮','组'])
        for i,row in enumerate(rows,1):
            d=dest/f'{i:02}';d.mkdir()
            w.writerow([d.name,*row])
            n,v,r,g=row
            (d/'任务.txt').write_text(task(n,v,g))
    print(dest)
