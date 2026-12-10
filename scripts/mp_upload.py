# -*- coding: utf-8 -*-
"""往指定 file input 上传文件（按父级 class 关键词定位）。

用法:
    python mp_upload.py --match=global-media --tab=editor 1.png 2.png 3.png

⚠ 上传只是「进素材库」。贴图编辑器要显示图片，还必须走对话框入口（scene=5），
   详见 SKILL.md 铁律 3。日常请直接用 mp_publish.py 一条命令跑完。
"""
import asyncio
import json
import os
import sys

from mp_cdp import MpSession, MpError

sys.stdout.reconfigure(encoding="utf-8")


async def main(args):
    match = ""
    tab = "editor"
    files = []
    for a in args:
        if a.startswith("--match="):
            match = a.split("=", 1)[1]
        elif a.startswith("--tab="):
            tab = a.split("=", 1)[1]
        else:
            files.append(a)
    missing = [f for f in files if not os.path.isfile(f)]
    if missing:
        raise MpError(f"文件不存在: {missing}")

    async with MpSession(tab=tab) as s:
        marker = f"data-mp-match-{match}"
        found = await s.js(f"""
        (()=>{{
          const inputs=[...document.querySelectorAll('input[type=file]')];
          const t=inputs.find(i=>{{
            let p=i.parentElement,s='';
            for(let k=0;k<6&&p;k++){{ s+=' '+String(p.className); p=p.parentElement; }}
            return s.includes({json.dumps(match)});
          }});
          if(!t) return 'NOTFOUND';
          t.setAttribute({json.dumps(marker)},'1');
          return 'FOUND';
        }})()""")
        print("[upload] input 定位:", found)
        if found != "FOUND":
            raise MpError(f"找不到匹配 '{match}' 的 file input")
        doc = await s._cdp("DOM.getDocument", {"depth": 1})
        root = doc["root"]["nodeId"]
        q = await s._cdp("DOM.querySelectorAll",
                         {"nodeId": root, "selector": f"input[type=file][{marker}]"})
        nids = q["nodeIds"]
        if not nids:
            raise MpError("DOM.querySelectorAll 未找到 input")
        r = await s._cdp("DOM.setFileInputFiles", {"nodeId": nids[0], "files": files})
        print("[upload] setFileInputFiles:", json.dumps(r)[:160])
        await s.js(f"""
        (()=>{{
          const i=document.querySelector('input[type=file][{json.dumps(marker)}]');
          if(i) i.dispatchEvent(new Event('change',{{bubbles:true}}));
          return 1;
        }})()""")
        print(f"[upload] 已提交 {len(files)} 个文件")


if __name__ == "__main__":
    try:
        asyncio.run(main(sys.argv[1:]))
    except MpError as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        sys.exit(2)
