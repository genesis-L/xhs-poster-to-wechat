# -*- coding: utf-8 -*-
"""打开已存草稿并核验内容（标题/描述/图片数/file_id/尺寸）。

用法:
    python mp_verify.py                      # 核验最近一个草稿（自动找 appmsgid）
    python mp_verify.py --appmsgid=<APPMSGID> # 核验指定草稿
    python mp_verify.py --shot out.png       # 顺便截图

自动从当前后台 URL 取 token，不再硬编码。
"""
import argparse
import asyncio
import json
import re
import sys

from mp_cdp import MpSession, MpError

sys.stdout.reconfigure(encoding="utf-8")

JS_STATE = """
(()=>{
  const vm=document.querySelector('.image-selector');
  const imgs=vm&&vm.__vue__?vm.__vue__.innerList.map(x=>({id:x.file_id,w:x.width,h:x.height})):null;
  return {url:location.href,
          title:(document.querySelector('.js_title')||{}).value||'',
          pms:[...document.querySelectorAll('.ProseMirror')].map(e=>(e.textContent||'').trim().slice(0,120)),
          imgs, body:(document.body.innerText||'').replace(/\\s+/g,' ').slice(0,260)};
})()
"""


def find_latest_draft(s):
    """从已打开的后台标签页 URL 里找 appmsgid（草稿编辑页 or 历史版本 URL）。"""
    m = re.search(r"appmsgid=(\d+)", s.tab_url())
    if m:
        return m.group(1)
    for t in s._mp_pages():
        m = re.search(r"appmsgid=(\d+)", t.get("url", ""))
        if m:
            return m.group(1)
    return None


async def main(a):
    async with MpSession(tab="draft") as s:
        token = s.current_token()
        appmsgid = a.appmsgid or find_latest_draft(s)
        if not appmsgid:
            raise MpError(
                "找不到 appmsgid。请显式传 --appmsgid=<ID>，\n"
                "  或先打开草稿箱页 https://mp.weixin.qq.com/cgi-bin/appmsg?action=list&type=10"
                "&token=%s&lang=zh_CN" % token)
        url = ("https://mp.weixin.qq.com/cgi-bin/appmsg?t=media/appmsg_edit&action=edit"
               f"&appmsgid={appmsgid}&type=77&token={token}&lang=zh_CN")
        print(f"[verify] 打开草稿 {appmsgid}")
        await s.navigate(url, wait=9)
        st = await s.js(JS_STATE)
        print(json.dumps(st, ensure_ascii=False, indent=2)[:1600])
        if a.shot:
            await s.screenshot(a.shot)
            print(f"[verify] 截图 → {a.shot}")
        # 校验项
        n = len(st.get("imgs") or [])
        checks = {
            "标题非空": bool(st.get("title")),
            "描述非空": any(p for p in st.get("pms", [])[1:]),
            "图片数=期望": n == a.expect,
            "类型type=77": "type=77" in st.get("url", ""),
        }
        print("[verify] 校验:", json.dumps(checks, ensure_ascii=False))
        if a.shot:
            await s.screenshot(a.shot)
        return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--appmsgid")
    p.add_argument("--shot")
    p.add_argument("--expect", type=int, default=7, help="期望图片数")
    a = p.parse_args()
    try:
        sys.exit(asyncio.run(main(a)))
    except MpError as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        sys.exit(2)
