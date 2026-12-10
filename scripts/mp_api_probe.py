# -*- coding: utf-8 -*-
"""在指定 mp.weixin 标签页上下文内执行 JS（自动带 cookie/token/同源）。

用法:
    python mp_api_probe.py <js文件或表达式> [--tab=editor|filepage|home|draft]
    python mp_api_probe.py --list

⚠ 传文件比传表达式稳：PowerShell 的引号/换行会把 JS 搞坏，写到 .js 文件再传路径。
"""
import asyncio
import json
import os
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
    expr = rest[0] if rest else "document.title"
    async with MpSession(tab=tab) as s:
        print("TAB:", s.tab_url()[:130])
        if os.path.isfile(expr):
            out = await s.js_file(expr)
        else:
            out = await s.js(expr)
        if isinstance(out, (dict, list)):
            out = json.dumps(out, ensure_ascii=False)
        print(out if out is not None else "(undefined)")


if __name__ == "__main__":
    if "--list" in sys.argv:
        import urllib.request
        port = int(os.environ.get("MP_CDP_PORT", "9444"))
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=10) as r:
            for t in json.loads(r.read().decode("utf-8")):
                if t.get("type") == "page":
                    print("-", t.get("url", "")[:130])
        sys.exit(0)
    try:
        asyncio.run(main(sys.argv[1:]))
    except MpError as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        sys.exit(2)
