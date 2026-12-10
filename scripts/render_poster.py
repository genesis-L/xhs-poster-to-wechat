# -*- coding: utf-8 -*-
"""底图 + 中文金句 → 1120×1504 贴图配图（Chrome headless 渲染）。

用法：
  python render_poster.py <底图.jpg> <标题> <落款> <输出.png> [选项]

选项（键=值，空格分隔）：
  title_px=92        主标题字号
  title_top=90       标题块顶部留白（px）
  veil=0.20          顶部白色渐变遮罩高度比例
  width=900          标题块最大宽度（px）
  title_color=#2f2f2f
  foot_color=#5f5f5f

设计口径：
  · 画布 1120×1504（微信贴图建议尺寸，首图自动作封面）
  · 底图 object-fit:cover 铺满裁切
  · 主标题：深灰无衬线黑体居中单行，浅色多重描边 + 投影，任何底色都清晰
  · 落款：半透明白胶囊底 + 深灰字，任何底色都清晰
"""
import base64
import os
import subprocess
import sys

W, H = 1120, 1504

# Chrome 路径自动探测：先看 CHROME_BIN 环境变量，再按常见安装位置找
CHROME_CANDIDATES = [
    os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
]


def find_chrome():
    env = os.environ.get("CHROME_BIN")
    if env and os.path.exists(env):
        return env
    for p in CHROME_CANDIDATES:
        if p and os.path.exists(p):
            return p
    raise SystemExit("找不到 Chrome。请安装 Chrome 或用 CHROME_BIN 环境变量指定可执行文件路径。")


def build_html(img_b64, title, footer, o):
    title_px = o["title_px"]
    title_top = o["title_top"]
    veil = o["veil"]
    width = o["width"]
    title_color = o["title_color"]
    foot_color = o["foot_color"]
    bar = o["bar"]
    foot_top = o["foot_top"]
    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<style>
  * {{ margin:0; padding:0; box-sizing:border-box; }}
  html,body {{ width:{W}px; height:{H}px; overflow:hidden; }}
  .wrap {{ position:relative; width:{W}px; height:{H}px; }}
  .bg {{ position:absolute; inset:0; width:100%; height:100%; object-fit:cover; }}
  .veil {{ position:absolute; left:0; top:0; width:100%; height:{int(H*veil)}%;
           background:linear-gradient(to bottom, rgba(255,255,255,.55) 0%,
                      rgba(255,255,255,.26) 55%, rgba(255,255,255,0) 100%); }}
  .zone {{ position:absolute; left:0; top:0; width:100%;
           display:flex; flex-direction:column; align-items:center;
           padding-top:{title_top}px; }}
  .title {{ max-width:{width}px; text-align:center;
            font-family:"Microsoft YaHei","PingFang SC","Noto Sans CJK SC","Source Han Sans SC",sans-serif;
            font-weight:800; font-size:{title_px}px; line-height:1.22;
            color:{title_color}; letter-spacing:3px;
            text-shadow:0 0 10px rgba(255,255,255,.95), 0 0 3px rgba(255,255,255,1),
                         0 2px 14px rgba(255,255,255,.85), 0 2px 4px rgba(0,0,0,.10); }}
  .bar {{ margin-top:{bar}px; width:{int(W*0.155)}px; height:4px;
          background:{title_color}; opacity:.42; border-radius:2px; }}
  .foot {{ position:absolute; left:0; top:{foot_top}px; width:100%; text-align:center; }}
  .foot span {{ display:inline-block; padding:12px 30px; border-radius:999px;
           background:rgba(255,255,255,.74);
           font-family:"Microsoft YaHei","PingFang SC","Noto Sans CJK SC",sans-serif;
           font-weight:400; font-size:{int(H*0.0225)}px; color:{foot_color};
           letter-spacing:2px; }}
</style></head>
<body><div class="wrap">
  <img class="bg" src="data:image/jpeg;base64,{img_b64}">
  <div class="veil"></div>
  <div class="zone"><div class="title">{title}</div><div class="bar"></div></div>
  <div class="foot"><span>{footer}</span></div>
</div></body></html>"""


def main():
    img, title, footer, out = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
    o = dict(title_px=92, title_top=90, veil=0.20, width=900,
             title_color="#2c2c2c", foot_color="#4a4a4a", bar=26, foot_top=int(H * 0.925))
    for kv in sys.argv[5:]:
        if "=" in kv:
            k, v = kv.split("=", 1)
            o[k] = int(v) if k in ("title_px", "title_top", "width", "bar", "foot_top") else float(v) if k == "veil" else v
    o["title_top"] = int(o["title_top"])
    o["width"] = int(o["width"])
    o["bar"] = int(o["bar"])
    o["foot_top"] = int(o["foot_top"])

    with open(img, "rb") as f:
        b64 = base64.b64encode(f.read()).decode()

    html = build_html(b64, title, footer, o)
    html_path = os.path.join(os.path.dirname(os.path.abspath(out)),
                             os.path.splitext(os.path.basename(out))[0] + ".html")
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html)

    url = "file:///" + os.path.abspath(html_path).replace("\\", "/")
    out = os.path.abspath(out)
    cmd = [find_chrome(), "--headless=new", "--disable-gpu", "--hide-scrollbars",
           f"--window-size={W},{H}", "--force-device-scale-factor=1",
           f"--screenshot={out}", url]
    r = subprocess.run(cmd, capture_output=True, timeout=180)
    ok = os.path.exists(out)
    print("rc", r.returncode, "| exists", ok,
          "| size", os.path.getsize(out) if ok else 0, "|", out)


if __name__ == "__main__":
    main()
