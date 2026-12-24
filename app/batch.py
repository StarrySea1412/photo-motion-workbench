"""Local-only unattended folder export. Never contacts Image Studio or an external provider."""
import argparse,sys,time
from assets import Library, DEMO, csv_file, ASPECTS
from engine import MODES
from jobs import Runner,err_text

def main():
    ap=argparse.ArgumentParser(description='把「待处理」内照片批量导出为无声 MP4。仅在本机运行。')
    ap.add_argument('--mode',choices=[*MODES,'all'],default='push')
    ap.add_argument('--aspect',choices=[*ASPECTS,'original'],default='3:4')
    ap.add_argument('--width',type=int,choices=[480,720,1080],default=1080)
    ap.add_argument('--fps',type=int,choices=[24,30],default=30)
    ap.add_argument('--seconds',type=float,default=3)
    ap.add_argument('--amplitude',type=float,default=1)
    ap.add_argument('--gif',action='store_true')
    ap.add_argument('--fit',action='store_true')
    ap.add_argument('--once',action='store_true')
    ap.add_argument('--caption',default='')
    ap.add_argument('--demo',action='store_true',help='只导出内置示例，用于检查安装。')
    a=ap.parse_args()
    lib=Library()
    print('微动工坊   /   离线批量导出\n',flush=True)
    if a.demo:photos,issues=[lib.load_file(DEMO)],[]
    else:photos,issues=lib.inbox()
    if issues:print('\n'.join(issues))
    if not photos:
        print('请把 JPG、PNG、HEIC 或 WebP 图片放入「待处理」，再双击本文件。\n本次没有可处理的照片。')
        return 1 if issues else 0
    q=Runner(lib)
    task=q.submit(dict(photos=photos,modes=list(MODES) if a.mode=='all' else [a.mode],width=a.width,fps=a.fps,
             seconds=a.seconds,aspect=a.aspect,amplitude=a.amplitude,loop=not a.once,gif=a.gif,fit=a.fit,caption=a.caption))
    folder=lib.out/task['id']
    print(f"共 {len(photos)} 张照片，将处理 {task['total']} 个镜头。\n保存到 {folder}",flush=True)
    if issues:csv_file(folder/'导入提示.csv',[['已跳过的项目'],*[[x] for x in issues]])
    prev=''
    try:
        while task['state']=='running':
            task=q.get(task['id'])
            line=f"{task['done']}/{task['total']}   {task['status']}"
            if line!=prev:print(line,flush=True)
            prev=line
            time.sleep(.4)
    except KeyboardInterrupt:
        q.stop.set()
        q.thread.join()
        return 130
    for row in task['rows']:
        if row[4]:print(row[0],row[4])
    for error in task['errors']:print(error)
    print('处理结束，详情见「结果清单.csv」。',flush=True)
    return 0 if task['state']=='done' else 2
if __name__=='__main__':
    try:sys.exit(main())
    except Exception as exc:
        print(err_text(exc));sys.exit(2)
