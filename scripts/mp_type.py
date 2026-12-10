# -*- coding: utf-8 -*-
"""在指定坐标输入文本（真实鼠标点击 + Input.insertText）—— 仅作诊断用途。

用法: python mp_type.py <x> <y> <文本> [--tab=editor]

⚠ 已知无效（实测）：CDP 鼠标事件对微信后台无效，导致点击落空，
   insertText 因此也进不了目标框。填标题/描述请用 mp_publish.py 里的
   execCommand('insertText') 方案（写进 ProseMirror）。
"""
import asyncio
import sys

from mp_cdp import MpSession, MpError

sys.stdout.reconfigure(encoding="utf-8")


async def main(args):
    tab = "editor"
    rest = []
    for a in args:
        if a.startswith("--tab="):
            tab = a.split("=", 1)[1]
        else:
            rest.append(a)
    if len(rest) < 3:
        raise MpError("用法: mp_type.py <x> <y> <文本>")
    x, y = float(rest[0]), float(rest[1])
    text = rest[2]
    async with MpSession(tab=tab) as s:
        print("TAB:", s.tab_url()[:110])
        for act in ("mouseMoved", "mousePressed", "mouseReleased"):
            p = {"type": "mouse", "x": x, "y": y, "button": "left", "clickCount": 1}
            if act == "mouseMoved":
                p.pop("button")
                p.pop("clickCount")
            p["buttons"] = 0 if act == "mouseReleased" else 1
            await s._cdp("Input.dispatchMouseEvent", p)
            await asyncio.sleep(0.12)
        await asyncio.sleep(0.4)
        await s._cdp("Input.insertText", {"text": text})
        await asyncio.sleep(0.8)
        print("typed at", x, y, "len", len(text))


if __name__ == "__main__":
    try:
        asyncio.run(main(sys.argv[1:]))
    except MpError as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        sys.exit(2)
