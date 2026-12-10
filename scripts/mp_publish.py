# -*- coding: utf-8 -*-
"""一条命令做完：上传素材 → 取 file_id → 注入编辑器 → 填标题描述 → 存草稿 → 核验。

用法（推荐日常使用）：
    python mp_publish.py --images "1.png,2.png,3.png" --title "标题" --desc "描述"
    python mp_publish.py --images-dir ./配图 --title "标题" --desc "描述" --order "1_封面.png,2_共鸣.png"

只建草稿，不群发。要群发需显式加 --publish（用户明确要求时）。

关键实现说明（踩坑固化）：
  1. 上传必须用素材库对话框的 input（class 含 global-media），scene 才是对的。
  2. CDP 鼠标事件对微信后台无效 → 全程 JS 触发 / 调内部 Vue 方法。
  3. file_id 从素材库页服务端渲染的 HTML 里正则提取。
  4. 贴图编辑器内部是 Vue 组件 .image-selector，注入走 formatList + onChange。
  5. 标题/描述是 ProseMirror，用 execCommand('insertText') 写入。
"""
import asyncio
import glob
import json
import os
import re
import sys

from mp_cdp import MpSession, MpError

sys.stdout.reconfigure(encoding="utf-8")

EDITOR_URL = ("https://mp.weixin.qq.com/cgi-bin/appmsg?t=media/appmsg_edit_v2"
              "&action=edit&isNew=1&type=77&createType=8&token={token}&lang=zh_CN")
FILEPAGE_URL = ("https://mp.weixin.qq.com/cgi-bin/filepage?type=2&begin=0&count=12"
                "&token={token}&lang=zh_CN")

# 上传：找 class 含 global-media 的 input
JS_FIND_UPLOAD_INPUT = """
(()=>{
  const inputs=[...document.querySelectorAll('input[type=file]')];
  const t=inputs.find(i=>{
    let p=i.parentElement,s='';
    for(let k=0;k<6&&p;k++){ s+=' '+String(p.className); p=p.parentElement; }
    return s.includes('global-media');
  });
  return t ? 'FOUND' : 'NOTFOUND';
})()
"""

# 打开素材库选择对话框
JS_OPEN_PICKER = """
(()=>{
  const vm=document.querySelector('.image-selector').__vue__;
  if(typeof vm.getImgFromLib!=='function') return 'NO_METHOD';
  try{ vm.getImgFromLib(7, function(){}); }catch(e){ return 'ERR:'+e.message; }
  return 'OK';
})()
"""

# 关掉对话框
JS_CLOSE_DIALOG = """
(()=>{
  let n=0;
  document.querySelectorAll('button,a,span,div').forEach(e=>{
    if(e.children.length===0 && (e.textContent||'').trim()==='取消'){
      const r=e.getBoundingClientRect(); if(r.width>0){ e.click(); n++; }
    }
  });
  return n;
})()
"""

# 注入图片列表
JS_INJECT = """
(async (items)=>{
  const el=document.querySelector('.image-selector');
  if(!el || !el.__vue__) return {ok:false,err:'no .image-selector'};
  const vm=el.__vue__;
  vm.innerList=[];
  await vm.formatList(items.map(x=>({file_id:x.file_id,url:x.url,loading:true,width:x.width,height:x.height})));
  vm.onChange();
  return {ok:true,n:vm.innerList.length,
          ids:vm.innerList.map(x=>x.file_id),
          sizes:vm.innerList.map(x=>x.width+'x'+x.height)};
})(%s)
"""

# 填标题与描述
JS_FILL = """
(()=>{
  const pms=[...document.querySelectorAll('.ProseMirror')];
  if(pms.length<2) return {ok:false,err:'ProseMirror 个数='+pms.length};
  const set=(el,txt)=>{
    el.focus();
    document.execCommand('selectAll',false,null);
    document.execCommand('insertText',false,txt);
    el.dispatchEvent(new Event('input',{bubbles:true}));
  };
  set(pms[0], %s);
  set(pms[1], %s);
  const ta=document.querySelector('.js_title');
  if(ta){ ta.value=%s; ta.dispatchEvent(new Event('input',{bubbles:true})); }
  return {ok:true,
          title:(document.querySelector('.js_title')||{}).value||'',
          p0:pms[0].textContent.slice(0,60), p1:pms[1].textContent.slice(0,120)};
})()
"""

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

JS_STATE = """
(()=>{
  const vm=document.querySelector('.image-selector');
  const imgs=vm&&vm.__vue__?vm.__vue__.innerList.map(x=>({id:x.file_id,w:x.width,h:x.height})):null;
  return {url:location.href, title:(document.querySelector('.js_title')||{}).value||'',
          pms:[...document.querySelectorAll('.ProseMirror')].map(e=>(e.textContent||'').trim().slice(0,120)),
          imgs, body:(document.body.innerText||'').replace(/\\s+/g,' ').slice(0,200)};
})()
"""


def log(step, msg):
    print(f"[{step}] {msg}", flush=True)


def collect_images(args):
    """按 --images / --images-dir 收集图片，返回 (路径列表, 期望顺序名列表)。"""
    files, order = [], []
    if args.images:
        for part in args.images.split(","):
            part = part.strip()
            if not part:
                continue
            if os.path.isfile(part):
                files.append(os.path.abspath(part))
                order.append(os.path.basename(part))
            else:
                hits = glob.glob(part)
                if not hits:
                    raise MpError(f"找不到图片: {part}")
                files.extend(os.path.abspath(h) for h in hits)
                order.extend(os.path.basename(h) for h in hits)
    if args.images_dir:
        pats = ["*.png", "*.jpg", "*.jpeg", "*.webp"]
        got = []
        for p in pats:
            got += glob.glob(os.path.join(args.images_dir, p))
        got.sort()
        files.extend(os.path.abspath(g) for g in got)
        order.extend(os.path.basename(g) for g in got)
    if args.order:
        want = [o.strip() for o in args.order.split(",") if o.strip()]
        idx = {os.path.basename(f): i for i, f in enumerate(files)}
        missing = [w for w in want if w not in idx]
        if missing:
            raise MpError(f"--order 里的文件不在图片集合中: {missing}")
        files = [files[idx[w]] for w in want]
        order = want
    # 去重保序
    seen, uf, uo = set(), [], []
    for f, o in zip(files, order):
        if f not in seen:
            seen.add(f)
            uf.append(f)
            uo.append(o)
    return uf, uo


async def upload_to_library(s, files):
    """打开素材库对话框 → 用它的 input 上传。"""
    await s.js(JS_CLOSE_DIALOG)
    r = await s.js(JS_OPEN_PICKER)
    log("picker", f"打开素材库对话框: {r}")
    if r != "OK":
        raise MpError(f"素材库对话框未打开 ({r})")
    await asyncio.sleep(3)
    # 定位 input 并塞文件
    found = await s.js(JS_FIND_UPLOAD_INPUT)
    log("upload", f"input 定位: {found}")
    if found != "FOUND":
        raise MpError("找不到素材库上传 input（global-media）")
    node_id = await s.js("""
    (()=>{
      const i=[...document.querySelectorAll('input[type=file]')].find(i=>{
        let p=i.parentElement,s='';
        for(let k=0;k<6&&p;k++){ s+=' '+String(p.className); p=p.parentElement; }
        return s.includes('global-media');
      });
      if(!i) return 0;
      i.setAttribute('data-mp-upload','1');
      return 1;
    })()""")
    if not node_id:
        raise MpError("无法标记上传 input")
    doc = await s._cdp("DOM.getDocument", {"depth": 1})
    root = doc["root"]["nodeId"]
    q = await s._cdp("DOM.querySelectorAll", {"nodeId": root,
                                             "selector": "input[type=file][data-mp-upload]"})
    nids = q["nodeIds"]
    if not nids:
        raise MpError("DOM.querySelectorAll 没找到上传 input")
    await s._cdp("DOM.setFileInputFiles", {"nodeId": nids[0], "files": files})
    log("upload", f"已提交 {len(files)} 个文件，等待入库…")
    await asyncio.sleep(10)
    await s.js(JS_CLOSE_DIALOG)
    log("picker", "已关闭素材库对话框")


async def fetch_file_ids(s, token, wanted_names):
    """从素材库页 HTML 里正则提取 file_id / cdn_url。"""
    await s.navigate(FILEPAGE_URL.format(token=token), wait=6)
    html = await s.js("document.documentElement.outerHTML")
    pat = re.compile(r'\{"file_id":(\d+),"name":"([^"]*)".*?"cdn_url":"([^"]+)"')
    found = {}
    for fid, name, url in pat.findall(html):
        found.setdefault(name, []).append((fid, url))
    out = []
    for name in wanted_names:
        if name not in found:
            raise MpError(f"素材库里找不到「{name}」，已入库名称: {sorted(found)[:30]}")
        fid, url = found[name][0]
        out.append({"name": name, "file_id": int(fid), "url": url})
    log("file_id", " → ".join(f"{o['name']}={o['file_id']}" for o in out))
    return out


async def fill_and_save(s, title, desc, publish=False):
    # 标题描述
    r = await s.js(JS_FILL % (json.dumps(title), json.dumps(desc), json.dumps(title)))
    log("fill", json.dumps(r, ensure_ascii=False))
    if not r.get("ok"):
        raise MpError(f"填标题/描述失败: {r}")
    await asyncio.sleep(1)
    # 点保存
    label = "发表" if publish else "保存为草稿"
    await s._cdp("Network.enable")
    btn = await s.js(JS_SAVE_BTN % json.dumps(label))
    log("save", f"点击「{label}」: {btn}")
    if btn == "NOT_FOUND":
        raise MpError(f"找不到「{label}」按钮")
    # 等请求返回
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
            if p.get("type") in ("XHR", "Fetch") and "operate_appmsg" in u:
                seen[p["requestId"]] = u
        elif m.get("method") == "Network.loadingFinished":
            rid = m["params"]["requestId"]
            if rid in seen:
                try:
                    rb = await s._cdp("Network.getResponseBody", {"requestId": rid})
                    body = rb.get("body", "")
                    log("save", f"响应: {body[:400]}")
                    mm = re.search(r'"appmsgid"\s*:\s*(\d+)', body)
                    if mm:
                        return int(mm.group(1))
                except Exception:
                    pass
    # 退路：从 URL 取
    await asyncio.sleep(2)
    mm = re.search(r"appmsgid=(\d+)", await s.js("location.href"))
    if mm:
        return int(mm.group(1))
    raise MpError("保存后未拿到 appmsgid")


async def main(args):
    files, names = collect_images(args)
    if not files:
        raise MpError("没有要上传的图片（用 --images 或 --images-dir）")
    log("input", f"{len(files)} 张: {names}")
    if len(args.title) > 20:
        raise MpError(f"标题超 20 字（微信限制）: {len(args.title)}")
    if len(args.desc) > 1000:
        raise MpError(f"描述超 1000 字（微信限制）: {len(args.desc)}")

    async with MpSession(tab="editor") as s:
        token = s.current_token()
        log("token", f"{token}  (来自 {s.tab_url()[:90]})")
        # 1) 先打开贴图编辑器（干净页）
        await s.navigate(EDITOR_URL.format(token=token), wait=8)
        has = await s.js("!!document.querySelector('.image-selector')")
        if not has:
            raise MpError("贴图编辑器未加载出 .image-selector 组件")
        log("editor", "贴图编辑器已就绪 (type=77)")
        # 2) 上传到素材库
        await upload_to_library(s, files)
        # 3) 取 file_id
        items = await fetch_file_ids(s, token, names)
        # 4) 回编辑器并注入
        await s.navigate(EDITOR_URL.format(token=token), wait=8)
        payload = json.dumps(items, ensure_ascii=False)
        inj = await s.js(JS_INJECT % payload)
        log("inject", json.dumps(inj, ensure_ascii=False))
        if not inj.get("ok") or inj.get("n") != len(items):
            raise MpError(f"注入图片失败: {inj}")
        # 5) 填标题描述 + 保存
        appmsgid = await fill_and_save(s, args.title, args.desc, publish=args.publish)
        log("done", f"appmsgid={appmsgid}  "
                    f"{'已发表' if args.publish else '仅存草稿（未群发）'}")
        # 6) 核验
        await asyncio.sleep(2)
        st = await s.js(JS_STATE)
        log("verify", json.dumps(st, ensure_ascii=False)[:900])
        out = args.out or "_tietu_result.json"
        with open(out, "w", encoding="utf-8") as f:
            json.dump({"appmsgid": appmsgid, "title": args.title,
                       "files": names, "items": items, "state": st,
                       "published": bool(args.publish)}, f, ensure_ascii=False, indent=2)
        log("out", out)
        return appmsgid


def parse_args():
    import argparse
    p = argparse.ArgumentParser(description="公众号贴图文章一键发布（默认只存草稿）")
    p.add_argument("--images", help="逗号分隔的图片路径或通配符")
    p.add_argument("--images-dir", help="目录（自动按文件名排序）")
    p.add_argument("--order", help="逗号分隔的目标顺序文件名")
    p.add_argument("--title", required=True, help="标题（≤20 字）")
    p.add_argument("--desc", required=True, help="描述（≤1000 字）")
    p.add_argument("--publish", action="store_true", help="发表（默认只存草稿！慎用）")
    p.add_argument("--out", help="结果 JSON 输出路径")
    return p.parse_args()


if __name__ == "__main__":
    try:
        asyncio.run(main(parse_args()))
    except MpError as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        sys.exit(2)
