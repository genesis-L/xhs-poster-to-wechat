# -*- coding: utf-8 -*-
"""按坐标点击（真实鼠标事件）—— 仅作诊断用途。

用法: python mp_click.py x y [x2 y2 ...] [--tab=editor]

⚠ 已知无效（实测）：`Input.dispatchMouseEvent` 对微信后台
   **完全无效** —— 连素材库对话框的「取消」和编辑器里的「保存为草稿」都点不动。
   本脚本保留仅用于验证「鼠标事件是否已恢复有效」，正常流程请用 mp_publish.py。
"""
import asyncio
import json
import sys

from mp_cdp import MpSession, MpError

sys.stdout.reconfigure(encoding="utf-8")


async def main(args):
    tab = "editor"
    pts = []
    for a in args:
        if a.startswith("--tab="):
            tab = a.split("=", 1)[1]
        else:
            pts.append(float(a))
    async with MpSession(tab=tab) as s:
        print("TAB:", s.tab_url()[:110])
        for i in range(0, len(pts) - 1, 2):
            x, y = pts[i], pts[i + 1]
            for act in ("mouseMoved", "mousePressed", "mouseReleased"):
                p = {"type": "mouse", "x": x, "y": y, "button": "left", "clickCount": 1}
                if act == "mouseMoved":
                    p.pop("button")
                    p.pop("clickCount")
                p["buttons"] = 0 if act == "mouseReleased" else 1
                await s._cdp("Input.dispatchMouseEvent", p)
                await asyncio.sleep(0.1)
            print("clicked", x, y)
            await asyncio.sleep(0.6)


if __name__ == "__main__":
    try:
        asyncio.run(main(sys.argv[1:]))
    except MpError as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        sys.exit(2)
