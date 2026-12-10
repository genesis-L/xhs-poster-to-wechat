"""MiniMax 官方生图 API 直连脚本（不走本地 ComfyUI）。

用法:
    python minimax_image.py --prompt "..." [--aspect 16:9] [--model image-01]
                             [--area 2K] [--n 1] [--key-var MINIMAX_API_KEY]
                             [--out 路径.jpg] [--optimizer true]

key 来源：Windows 注册表 HKCU\\Environment（DSH 会清洗进程 env，读不到）。
全程不打印 key 本身，只打印变量名与长度。
产物按真实文件签名定扩展名，避免 JPEG 存成 .png 导致读图失败。
"""
import argparse
import base64
import json
import os
import re
import struct
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

# 国内站优先，按顺序回退到备用 key
HOSTS = ["https://api.minimax.chat", "https://api.minimax.cn",
         "https://api.minimaxi.com"]

# 默认 key 尝试顺序
KEY_ORDER = ["MINIMAX_API_KEY", "MINIMAX_API_KEY_ALT"]

KEY_RE = re.compile(r"minimax", re.I)

# 实测合法枚举（参数校验阶段探测，非法值返回 2013 invalid params）
# image-01      : 1:1 2:3 3:2 3:4 4:3 9:16 16:9 21:9
# H3-Image      : 1:1 2:3 3:2 4:3 9:16 16:9 21:9 5:4 8:5 9:21 1:3 7:4 11:16
# H3-Image area : 1K / 2K / 省略
ASPECT_IMAGE01 = {"1:1", "2:3", "3:2", "3:4", "4:3", "9:16", "16:9", "21:9"}
ASPECT_H3 = {"1:1", "2:3", "3:2", "3:4", "4:3", "9:16", "16:9", "21:9",
             "5:4", "8:5", "9:21", "1:3", "7:4", "11:16"}
AREA_H3 = {"1K", "2K", ""}


# ---------- 凭据 ----------

def read_reg_keys():
    """读 HKCU\\Environment 里的 MiniMax key。"""
    out = []
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as rk:
            i = 0
            while True:
                try:
                    name, val, _ = winreg.EnumValue(rk, i)
                except OSError:
                    break
                i += 1
                if isinstance(val, str) and len(val) > 20 and KEY_RE.search(name):
                    out.append((name, val))
    except Exception as e:
        print(f"[warn] 注册表读取失败: {e}")
    # 进程环境变量作为补充
    for k, v in os.environ.items():
        if v and len(v) > 20 and KEY_RE.search(k):
            out.append((k, v))
    return out


def pick_keys(key_var=None):
    """按优先级选 key；返回 [(变量名, key)]"""
    allk = read_reg_keys()
    if not allk:
        return []
    by_name = dict(allk)
    ordered = []
    if key_var:
        if key_var in by_name:
            ordered.append((key_var, by_name[key_var]))
        else:
            print(f"[warn] 指定变量 {key_var} 不存在")
    for name in KEY_ORDER:
        if name in by_name and name not in [n for n, _ in ordered]:
            ordered.append((name, by_name[name]))
    for name, val in allk:
        if name not in [n for n, _ in ordered]:
            ordered.append((name, val))
    return ordered


# ---------- 文件格式 ----------

def sniff(b):
    """返回 (ext, width, height)。识别 png/jpg/webp/gif。"""
    if b[:8] == b"\x89PNG\r\n\x1a\n":
        w, h = struct.unpack(">II", b[16:24])
        return "png", w, h
    if b[:2] == b"\xff\xd8":
        i = 2
        while i < len(b) - 9:
            if b[i] != 0xFF:
                i += 1
                continue
            m = b[i + 1]
            if m in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
                     0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                h, w = struct.unpack(">HH", b[i + 5:i + 9])
                return "jpg", w, h
            if m in (0xD8, 0xD9) or 0xD0 <= m <= 0xD7:
                i += 2
                continue
            seg = struct.unpack(">H", b[i + 2:i + 4])[0]
            i += 2 + seg
        return "jpg", 0, 0
    if b[:4] == b"RIFF" and b[8:12] == b"WEBP":
        return "webp", 0, 0
    if b[:6] in (b"GIF87a", b"GIF89a"):
        return "gif", 0, 0
    return "bin", 0, 0


# ---------- 调用 ----------

def call(url, payload, key, timeout=300, retries=3):
    """发起请求。网络偶发 SSL EOF 时重试（实测国内站会抖）。"""
    data = json.dumps(payload).encode()
    last = None
    for attempt in range(1, retries + 1):
        req = urllib.request.Request(
            url, data=data,
            headers={"Content-Type": "application/json",
                     "Authorization": "Bearer " + key,
                     "X-Api-Key": key})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError:
            raise
        except Exception as e:
            last = e
            if attempt < retries:
                time.sleep(1.5 * attempt)
    raise last


def extract(resp):
    """两种返回结构都要兼容：
    image-01 系  : data = {image_urls:[...], image_base64:[...]}
    H3-Image 系  : data = [{url:...}]
    """
    urls, b64s = [], []
    data = resp.get("data")
    if data is None:
        data = resp.get("output") or {}
    if isinstance(data, list):
        for item in data:
            if isinstance(item, dict):
                u = item.get("url") or item.get("image_url")
                if u:
                    urls.append(u)
                b = item.get("b64_json") or item.get("image_base64")
                if b:
                    b64s.append(b)
    elif isinstance(data, dict):
        urls = data.get("image_urls") or data.get("images") or data.get("urls") or []
        b64s = (data.get("image_base64") or data.get("image_base64s")
                or data.get("b64_json") or [])
    if isinstance(urls, str):
        urls = [urls]
    if isinstance(b64s, str):
        b64s = [b64s]
    return urls, b64s


def download(url, timeout=180, retries=4):
    """下载图片。OSS 图床偶发 SSL EOF，需要重试。

    回退链：urllib 多次重试 → curl.exe（独立 TLS 栈，绕开 Python SSL 问题）。
    """
    last = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:
            last = e
            if attempt < retries:
                time.sleep(2 * attempt)

    # 回退 1：curl.exe
    try:
        import subprocess
        tmp = Path(os.environ.get("TEMP", ".")) / f"_mm_dl_{os.getpid()}.bin"
        cp = subprocess.run(
            ["curl.exe", "-sS", "-L", "--retry", "3", "--retry-delay", "2",
             "-A", "Mozilla/5.0", "-o", str(tmp), url],
            capture_output=True, timeout=timeout)
        if cp.returncode == 0 and tmp.exists() and tmp.stat().st_size > 1024:
            b = tmp.read_bytes()
            tmp.unlink(missing_ok=True)
            print("   [download] 用 curl 成功")
            return b
        tmp.unlink(missing_ok=True)
    except Exception as e:
        print(f"   [download] curl 失败: {type(e).__name__}")
    raise last


def save_all(resp, out_path, stem):
    urls, b64s = extract(resp)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    saved = []
    for i, u in enumerate(urls):
        if isinstance(u, dict):
            u = u.get("url") or u.get("image_url")
        if not u:
            continue
        b = download(u)
        ext, w, h = sniff(b)
        p = out_path.with_name(f"{out_path.stem}_{i}.{ext}")
        p.write_bytes(b)
        saved.append((p, ext, w, h, len(b)))
    for i, s in enumerate(b64s):
        if isinstance(s, dict):
            s = s.get("b64_json") or s.get("image_base64") or s.get("data")
        if not s:
            continue
        b = base64.b64decode(s.split(",")[-1])
        ext, w, h = sniff(b)
        # base64 是主路径（默认），用主文件名；url 模式才加 _b 区分
        stem = out_path.stem if len(b64s) == 1 and len(urls) == 0 else f"{out_path.stem}_b{i}"
        p = out_path.with_name(f"{stem}.{ext}")
        p.write_bytes(b)
        saved.append((p, ext, w, h, len(b)))
    return saved

def to_data_uri(path):
    """参考图转 base64 data URI（image_file 要求这个格式）。

    实测：裸 base64 不行，必须带 data:<mime>;base64, 前缀。
    """
    p = Path(path)
    b = p.read_bytes()
    ext, w, h = sniff(b)
    mime = {"png": "image/png", "jpg": "image/jpeg", "webp": "image/webp",
            "gif": "image/gif"}.get(ext, "application/octet-stream")
    return f"data:{mime};base64," + base64.b64encode(b).decode()


def build_payload(a):
    """构造请求体。

    ⚠️ 关键坑 1：prompt_optimizer 必须是 JSON 布尔值 true/false。
       传字符串 "true" 会返回 2013 invalid params（实测踩过）。

    ⚠️ 关键坑 2：response_format 用 "base64" 而不是 "url"。
       url 模式下图片存在 OSS 图床，本机拉取会偶发
       "SSL: UNEXPECTED_EOF_WHILE_READING"（实测多次失败）；
       base64 直接随响应返回，绕开下载环节，稳定。
    """
    if a.model == "MiniMax-H3-Image":
        p = {"model": a.model, "prompt": a.prompt, "aspect_ratio": a.aspect}
        if a.area and a.area in AREA_H3:
            p["area"] = a.area
        return p, "/v1/images/generations"
    fmt = "base64" if a.format == "auto" else a.format
    p = {"model": a.model, "prompt": a.prompt, "aspect_ratio": a.aspect,
         "response_format": fmt, "n": int(a.n),
         "prompt_optimizer": bool(a.optimizer)}   # ← 布尔值，不是字符串
    # 主体参考（image-01-live + subject_reference 受理成功）
    if a.ref_image:
        p["subject_reference"] = [{
            "type": a.ref_type,
            "image_file": to_data_uri(a.ref_image),
            "prompt": a.ref_prompt or "",
        }]
        print(f"   [ref] subject_reference type={a.ref_type} "
              f"file={Path(a.ref_image).name}")
    return p, "/v1/image_generation"


def main():
    ap = argparse.ArgumentParser(description="MiniMax 官方生图 API 直连")
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--model", default="image-01",
                    choices=["image-01", "image-01-live", "MiniMax-H3-Image"])
    ap.add_argument("--aspect", default="16:9")
    ap.add_argument("--area", default="2K", help="仅 H3-Image 生效：1K/2K/4K")
    ap.add_argument("--n", type=int, default=1)
    ap.add_argument("--optimizer", default="true", choices=["true", "false"])
    ap.add_argument("--key-var", default=None)
    ap.add_argument("--format", default="auto", choices=["auto", "url", "base64"],
                    help="auto=base64（推荐，绕开 OSS 下载抖动）")
    ap.add_argument("--ref-image", default=None,
                    help="参考图路径；走 subject_reference（主体复刻）")
    ap.add_argument("--ref-type", default="character",
                    choices=["character", "object", "scene"],
                    help="subject_reference 的 type（官方另支持 object/scene）")
    ap.add_argument("--ref-prompt", default="",
                    help="参考图的角色特征描述，如「同一位女性角色，米色风衣」")
    ap.add_argument("--out", default="minimax_out.jpg")
    a = ap.parse_args()

    if len(a.prompt) > 1500:
        print(f"[warn] prompt {len(a.prompt)} 字符，超过 image-01 的 1500 上限")

    allowed = ASPECT_H3 if a.model == "MiniMax-H3-Image" else ASPECT_IMAGE01
    if a.aspect not in allowed:
        print(f"[ABORT] aspect_ratio '{a.aspect}' 不在 {a.model} 的合法枚举内")
        print(f"        合法值: {' '.join(sorted(allowed))}")
        return 2

    keys = pick_keys(a.key_var)
    if not keys:
        print("[ABORT] 找不到 MiniMax key（注册表 HKCU\\Environment 与进程 env 都没有）")
        return 2
    print(f"[keys] 候选: {[(n, len(v)) for n, v in keys]}")

    payload, path = build_payload(a)

    for kn, kv in keys:
        for host in HOSTS:
            url = host + path
            print(f"[call] {url} model={a.model} aspect={a.aspect} key={kn}")
            try:
                resp = call(url, payload, kv)
            except urllib.error.HTTPError as e:
                body = e.read()[:200].decode("utf-8", "replace")
                print(f"   HTTP {e.code} {body}")
                continue
            except Exception as e:
                print(f"   ERR {type(e).__name__}: {str(e)[:120]}")
                continue
            br = resp.get("base_resp") or {}
            if br.get("status_code"):
                print(f"   base_resp={br}")
                continue
            # 到这里说明 API 已受理并返回了图片地址 —— 下载失败不算端点失败
            # H3-Image 额外返回 size / revised_prompt / usage，一并打印
            if isinstance(resp.get("data"), list) and resp["data"]:
                it = resp["data"][0]
                if isinstance(it, dict):
                    if it.get("size"):
                        print(f"   [meta] size={it['size']} "
                              f"output_format={resp.get('output_format')}")
                    if it.get("revised_prompt"):
                        rp = it["revised_prompt"]
                        print(f"   [meta] 提示词已被模型改写 ({len(rp)} 字符)")
                        print(f"   [meta] revised_prompt: {rp[:200]}")
                    if resp.get("usage"):
                        print(f"   [meta] usage={resp['usage']}")
            try:
                saved = save_all(resp, a.out, Path(a.out).stem)
            except Exception as e:
                print(f"   [生成成功但下载失败] {type(e).__name__}: {str(e)[:120]}")
                continue
            if not saved:
                print("   返回里没有图片字段:", json.dumps(resp, ensure_ascii=False)[:250])
                continue
            print("[OK] 出图成功")
            for p, ext, w, h, n in saved:
                ok = "OK" if n > 1024 and ext != "bin" else "FAIL"
                print(f"   [{ok}] {p}  {ext} {w}x{h} {n}B")
            return 0
    print("[FAIL] 全部 key / 域名组合都失败")
    return 1


if __name__ == "__main__":
    sys.exit(main())
