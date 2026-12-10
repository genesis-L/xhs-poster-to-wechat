# -*- coding: utf-8 -*-
"""打开草稿箱页 / 查草稿列表接口。

用法:
    python mp_drafts.py                 # 打开草稿箱页并列出可见草稿标题
    python mp_drafts.py --shot=out.png  # 顺便截图

⚠ 坑：后台 `action=list` 返回的是「历史图文素材」，不是草稿箱；
   草稿要用 appmsgid 直达核验（见 mp_verify.py）。
   本脚本只做可视化辅助，不作为核验依据。
"""
import asyncio
import sys

from mp_cdp import MpSession, MpError

sys.stdout.reconfigure(encoding="utf-8")

JS_SCAN = """
(()=>{
  const t=(document.body.innerText||'').replace(/\\s+/g,' ');
  const html=document.documentElement.innerHTML||'';
  const ids=[...new Set((location.href+' '+html).match(/appmsgid=(\d+)/g)||[])];
  return {url:location.href.slice(0,140), ids:ids.slice(0,20), text:t.slice(0,900)};
})()
"""


async def main(args):
    shot = None
    for a in args:
        if a.startswith("--shot="):
            shot = a.split("=", 1)[1]
    async with MpSession(tab="home") as s:
        token = s.current_token()
        url = ("https://mp.weixin.qq.com/cgi-bin/appmsg?action=list&type=10"
               f"&token={token}&lang=zh_CN")
        print("[drafts] 打开:", url)
        await s.navigate(url, wait=8)
        st = await s.js(JS_SCAN)
        print("URL:", st["url"])
        print("appmsgid 片段:", st["ids"])
        print("页面文本:", st["text"][:900])
        if shot:
            await s.screenshot(shot)
            print("[drafts] 截图 →", shot)


if __name__ == "__main__":
    try:
        asyncio.run(main(sys.argv[1:]))
    except MpError as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        sys.exit(2)
