# -*- coding: utf-8 -*-
"""点「保存为草稿」并监听 XHR 返回，打印 appmsgid。

用法: python mp_save.py [--publish] [--tab=editor]

⚠ 默认只点「保存为草稿」。加 --publish 才点「发表」。
"""
import asyncio
import json
import re
import sys

from mp_cdp import MpSession, MpError

sys.stdout.reconfigure(encoding="utf-8")

JS_SAVE_BTN = """
(()=>{
  const btn=[...document.querySelectorAll('button,a,span,div')].find(e=>
    e.children.length===0 && (e.textContent||'').trim()===%s && e.getBoundingClientRect().width>0);
  if(!btn) return 'NOT_FOUND';
  const r=btn.getBoundingClientRect();
  btn.click();
  return JSON.stringify({tag:btn.tagName, x:Math.round(r.x), y:Math.round(r.y)});
})()
"""


async def main(args):
    publish = "--publish" in args
    tab = "editor"
    for a in args:
        if a.startswith("--tab="):
            tab = a.split("=", 1)[1]
    label = "发表" if publish else "保存为草稿"
    async with MpSession(tab=tab) as s:
        await s._cdp("Network.enable")
        btn = await s.js(JS_SAVE_BTN % json.dumps(label))
        print(f"[save] 点击「{label}」: {btn}")
        if btn == "NOT_FOUND":
            raise MpError(f"找不到「{label}」按钮")
        seen = {}
        end = asyncio.get_event_loop().time() + 25
        while asyncio.get_event_loop().time() < end:
            try:
                m = json.loads(await asyncio.wait_for(s._ws.recv(), timeout=8))
            except asyncio.TimeoutError:
                break
            if m.get("method") == "Network.requestWillBeSent":
                p = m["params"]
                u = p.get("request", {}).get("url", "")
                if p.get("type") in ("XHR", "Fetch") and "mp.weixin.qq.com" in u:
                    seen[p["requestId"]] = (u, p.get("request", {}).get("postData", "")[:400])
            elif m.get("method") == "Network.loadingFinished":
                rid = m["params"]["requestId"]
                if rid in seen:
                    u, pd = seen[rid]
                    try:
                        rb = await s._cdp("Network.getResponseBody", {"requestId": rid})
                        body = rb.get("body", "")
                        print("---", u[:150])
                        if pd:
                            print("  POST:", pd[:300])
                        print("  RESP:", body[:600])
                        mm = re.search(r'"appmsgid"\s*:\s*(\d+)', body)
                        if mm:
                            print(f"[save] appmsgid={mm.group(1)}")
                    except Exception:
                        pass
        await asyncio.sleep(2)
        href = await s.js("location.href")
        mm = re.search(r"appmsgid=(\d+)", href or "")
        if mm:
            print(f"[save] appmsgid={mm.group(1)}  （来自 URL）")


if __name__ == "__main__":
    try:
        asyncio.run(main(sys.argv[1:]))
    except MpError as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        sys.exit(2)
