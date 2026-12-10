# -*- coding: utf-8 -*-
"""公众号后台 CDP 公共库：连接、找标签页、取 token、跑 JS。

所有 mp_* 脚本共用。核心能力：
  - 连接已登录 Chrome 的 CDP 端口（默认 9444）
  - 按 URL 特征挑标签页（filepage 素材库 / appmsg_edit 编辑器 / home 后台）
  - 从当前页面 URL 自动解析 token（token 会变，绝不硬编码）
  - 在页面上下文执行 JS（自动带 cookie、referer、同源）

用法（作为库）：
    from mp_cdp import MpSession, run_js
    with MpSession(tab="editor") as s:
        print(s.js("document.title"))
"""
import asyncio
import json
import os
import re
import sys
import urllib.request

import websockets

sys.stdout.reconfigure(encoding="utf-8")

DEFAULT_PORT = int(os.environ.get("MP_CDP_PORT", "9444"))

# 标签页 URL 特征 → 简短 key
TAB_PATTERNS = {
    "filepage": "filepage",          # 素材库
    "editor": "appmsg_edit_v2",       # 贴图/图文编辑器
    "draft": "action=edit&appmsgid",  # 已存草稿（编辑态）
    "home": "/home",                  # 后台首页
}


class MpError(RuntimeError):
    pass


class MpSession:
    """一个 mp.weixin.qq.com 标签页的 CDP 会话。"""

    def __init__(self, tab="editor", port=None, create_if_missing=True):
        self.tab = tab
        self.port = port or DEFAULT_PORT
        self.create_if_missing = create_if_missing
        self._ws = None
        self._cid = 0
        self._tab = None

    # ---------- 标签页发现 ----------

    def _list_targets(self):
        url = f"http://127.0.0.1:{self.port}/json/list"
        with urllib.request.urlopen(url, timeout=10) as r:
            return json.loads(r.read().decode("utf-8"))

    def _mp_pages(self):
        return [t for t in self._list_targets()
                if t.get("type") == "page" and "mp.weixin.qq.com" in t.get("url", "")]

    def find_tab(self):
        pages = self._mp_pages()
        if not pages:
            raise MpError(
                "没有找到已打开的 mp.weixin.qq.com 标签页。\n"
                "  → 先用带 CDP 端口的 Chrome 打开 https://mp.weixin.qq.com 并扫码登录。\n"
                "  → 确认端口：python mp_cdp.py --list  （默认 9444，可用 MP_CDP_PORT 覆盖）")
        pat = TAB_PATTERNS.get(self.tab)
        if pat:
            sel = [t for t in pages if pat in t.get("url", "")]
            if sel:
                return sel[0]
            if not self.create_if_missing:
                raise MpError(f"没有 {self.tab} 标签页（现有：{[t.get('url','')[:70] for t in pages]}）")
        # 回退：编辑器 > 草稿 > 素材库 > 任意
        for key in ("appmsg_edit_v2", "appmsgid", "filepage"):
            sel = [t for t in pages if key in t.get("url", "")]
            if sel:
                return sel[0]
        return pages[0]

    def current_token(self):
        """从任一 mp 页面 URL 里解析 token（token 会变，必须运行时取）。"""
        for t in self._mp_pages():
            m = re.search(r"token=(\d+)", t.get("url", ""))
            if m:
                return m.group(1)
        # 退路：从当前 tab URL 取
        if self._tab:
            m = re.search(r"token=(\d+)", self._tab.get("url", ""))
            if m:
                return m.group(1)
        raise MpError("解析不到 token，请确认已登录后台并至少打开一个后台页面")

    def tab_url(self):
        return self._tab.get("url", "") if self._tab else ""

    # ---------- CDP 基础 ----------

    async def _cdp(self, method, params=None):
        self._cid += 1
        mid = self._cid
        await self._ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        while True:
            msg = json.loads(await self._ws.recv())
            if msg.get("id") == mid:
                if "error" in msg:
                    raise MpError(f"{method} 失败: {msg['error']}")
                return msg.get("result", {})

    async def _open(self):
        self._tab = self.find_tab()
        self._ws = await websockets.connect(
            self._tab["webSocketDebuggerUrl"], max_size=120 * 1024 * 1024)

    async def _close(self):
        if self._ws:
            try:
                await self._ws.close()
            except Exception:
                pass
            self._ws = None

    async def js(self, expression, await_promise=True):
        """在页面上下文执行 JS，返回值（自动 unwrap）。"""
        r = await self._cdp("Runtime.evaluate", {
            "expression": expression,
            "returnByValue": True,
            "awaitPromise": await_promise,
        })
        if r.get("exceptionDetails"):
            raise MpError("JS 异常: " + json.dumps(r["exceptionDetails"], ensure_ascii=False)[:1500])
        res = r.get("result", {})
        if res.get("subtype") == "error":
            raise MpError("JS 错误: " + str(res.get("description"))[:800])
        return res.get("value")

    async def js_file(self, path):
        with open(path, encoding="utf-8") as f:
            return await self.js(f.read())

    async def navigate(self, url, wait=8):
        await self._cdp("Page.navigate", {"url": url})
        await asyncio.sleep(wait)

    async def screenshot(self, path):
        import base64
        r = await self._cdp("Page.captureScreenshot", {"format": "png"})
        with open(path, "wb") as f:
            f.write(base64.b64decode(r["data"]))
        return path

    async def __aenter__(self):
        await self._open()
        return self

    async def __aexit__(self, *exc):
        await self._close()
        return False


def run_js(expr_or_file, tab="editor", port=None):
    """同步跑一段 JS 并打印结果（给命令行用）。"""
    async def _run():
        async with MpSession(tab=tab, port=port) as s:
            if os.path.isfile(expr_or_file):
                out = await s.js_file(expr_or_file)
            else:
                out = await s.js(expr_or_file)
            if isinstance(out, (dict, list)):
                out = json.dumps(out, ensure_ascii=False)
            print(out if out is not None else "(undefined)")
    asyncio.run(_run())


if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] == "--list":
        port = int(os.environ.get("MP_CDP_PORT", "9444"))
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=10) as r:
            for t in json.loads(r.read().decode("utf-8")):
                if t.get("type") == "page":
                    print(f"- {t.get('url','')[:120]}")
        sys.exit(0)
    if not args:
        print("用法: python mp_cdp.py [--tab=editor|filepage|draft|home] <js文件或表达式>")
        print("      python mp_cdp.py --list")
        sys.exit(1)
    tab = "editor"
    rest = []
    for a in args:
        if a.startswith("--tab="):
            tab = a.split("=", 1)[1]
        else:
            rest.append(a)
    run_js(rest[0] if rest else "document.title", tab=tab)
