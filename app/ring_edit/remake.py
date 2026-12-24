"""Rebuild the calibrated ring examples locally. No network, provider or account is used."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lower_render import BASE, s, video, natural, gif
from assets import Library
from loop_natural import shortloop, compare
from macro import macro

def main():
    parser=argparse.ArgumentParser(description='用随包素材离线重制橙花戒指示例。')
    parser.add_argument('--all',action='store_true',help='另做 4 秒循环、四种动图、两条对照、两条 6 秒剪辑和 11 秒配乐版。')
    args=parser.parse_args()
    hashes=json.loads(Path(__file__).with_name('sources.json').read_text(encoding='utf8'))
    for name,digest in hashes.items():
        inp=s/name
        if not inp.is_file() or hashlib.sha256(inp.read_bytes()).hexdigest()!=digest:
            parser.error('随包示例已变动，请使用原版的 '+name+'。自己的素材请改用网页的选帧续拍。')
    lib=Library(BASE)
    folder=lib.new('橙花重制')
    print(folder,flush=True)
    full=folder/'橙花戒指_自然抬放.mp4'
    video(full,natural(),crf=14)
    if args.all:
        import coffee_edit,coffee_score
        loop=folder/'橙花戒指_自然抬放循环.mp4'
        video(loop,shortloop(),crf=14)
        video(folder/'橙花戒指_倒放与续拍对比.mp4',compare(s/'橙花戒指_抬杯循环_花心修复.mp4',loop),crf=15)
        video(folder/'橙花戒指_放杯修复前后.mp4',macro(full),crf=14)
        for p in (full,loop):gif(p,p.with_suffix('.gif'))
        score=folder/'配乐.wav'
        coffee_score.render(score)
        coffee_edit.edit(full,folder/'橙花戒指_窗边一口咖啡.mp4',score)
        import reel
        coffee_score.render(folder/'六秒配乐.wav',short=True)
        for kind in ('motion','photos'):
            info=reel.build(lib,folder,dict(sample=True,variant=kind,gif=True),sample_loop=loop)
            (folder/'剪辑记录.json').replace(folder/(Path(info['files'][0]).stem+'_剪辑记录.json'))
            print('完成',info['files'][0],flush=True)
    print('已完成，文件均保存在 '+str(folder),flush=True)
if __name__=='__main__':main()
