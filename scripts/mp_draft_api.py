#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""公众号贴图草稿 · 微信开放平台官方 API 路线（与浏览器 CDP 路线并列的第二条通道）。

两条通道的取舍：
  · mp_publish.py（浏览器 CDP）：不需要任何密钥，扫码登录即可；但依赖本机 Chrome、
    登录态会过期，Chrome 136+ 还要单独指定用户数据目录。
  · 本脚本（官方 API）：不需要浏览器、不需要扫码登录；但需要 AppID + AppSecret，
    并且必须在公众平台把本机公网 IP 加进「IP 白名单」。

本脚本**只创建草稿**，绝不调用 freepublish/submit 发表。

用法:
    export WECHAT_APPID=xxxx  WECHAT_APPSECRET=xxxx        # Windows 也可写进注册表 HKCU\\Environment
    python mp_draft_api.py --mode token                     # 1. 验证密钥 + IP 白名单是否通过
    python mp_draft_api.py --mode batchget                  # 2. 列出草稿箱，看每条的 article_type
    python mp_draft_api.py --mode draft --images a.png b.png --title "标题" --desc "描述"

密钥只从环境变量读取，不接受命令行明文传入；日志里永不打印 secret 与完整的 access_token。

接口文档:
    https://developers.weixin.qq.com/doc/subscription/api/draftbox/draftmanage/api_draft_add
"""
import argparse
import json
import mimetypes
import os
import sys
import urllib.parse
import urllib.request
import uuid

API = "https://api.weixin.qq.com/cgi-bin"

ERR_HINTS = {
    40013: "AppID 不正确，检查 WECHAT_APPID",
    40125: "AppSecret 不正确，检查 WECHAT_APPSECRET",
    40164: "调用 IP 不在白名单：公众平台「设置与开发 → 基本配置 → IP 白名单」加上本机公网 IP",
    48001: "该接口无权限：检查「公众平台 → 开发者中心 → 接口权限」，账号类型可能不支持",
    41001: "缺少 access_token",
    45009: "接口调用频次超限，等一会儿再试",
    41002: "缺少 media_id",
    43002: "请求方法不对（draft/get 必须是 POST）",
}


class ApiError(Exception):
    def __init__(self, errcode, errmsg):
        super().__init__("errcode=%s errmsg=%s" % (errcode, errmsg))
        self.errcode = errcode
        self.errmsg = errmsg


def _read_env(name):
    v = os.environ.get(name)
    if not v and sys.platform == "win32":
        try:
            import winreg
            k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Environment")
            v, _ = winreg.QueryValueEx(k, name)
            winreg.CloseKey(k)
        except OSError:
            v = None
    if not v:
        raise SystemExit(
            "缺少环境变量 %s\n"
            "  macOS/Linux: export %s=你的值\n"
            "  Windows:     setx %s 你的值  （或写进注册表 HKCU\\Environment）" % (name, name, name)
        )
    return str(v).strip()


def _mask(tok):
    if not tok:
        return "(空)"
    if len(tok) <= 12:
        return tok[:2] + "***"
    return tok[:6] + "..." + tok[-4:]


def _call(url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        try:
            j = json.loads(body)
        except json.JSONDecodeError:
            raise SystemExit("HTTP %s 返回非 JSON：%s" % (e.code, body[:200]))
    try:
        j = json.loads(body)
    except json.JSONDecodeError:
        raise SystemExit("返回不是 JSON：%s" % body[:200])
    if isinstance(j, dict) and j.get("errcode") not in (None, 0):
        hint = ERR_HINTS.get(j["errcode"], "")
        raise ApiError(j["errcode"], "%s%s" % (j.get("errmsg", ""), ("  —— " + hint) if hint else ""))
    return j


def get_token(appid, secret):
    q = urllib.parse.urlencode(
        {"grant_type": "client_credential", "appid": appid, "secret": secret}
    )
    j = _call("%s/token?%s" % (API, q))
    return j["access_token"], j.get("expires_in", 7200)


def upload_image(token, path):
    """上传到永久素材库，返回 media_id（图片消息的 image_media_id 必须是永久 MediaID）。"""
    boundary = "----xhs" + uuid.uuid4().hex
    ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
    with open(path, "rb") as f:
        img = f.read()
    body = b""
    body += ("--%s\r\n" % boundary).encode()
    body += (
        'Content-Disposition: form-data; name="media"; filename="%s"\r\n'
        % os.path.basename(path)
    ).encode("utf-8")
    body += ("Content-Type: %s\r\n\r\n" % ctype).encode()
    body += img + b"\r\n"
    body += ("--%s--\r\n" % boundary).encode()
    headers = {
        "Content-Type": "multipart/form-data; boundary=%s" % boundary,
        "Content-Length": str(len(body)),
    }
    j = _call(
        "%s/material/add_material?access_token=%s&type=image" % (API, token),
        data=body,
        headers=headers,
    )
    return j["media_id"]


def add_draft(token, title, desc, media_ids):
    """新建「图片消息(newspic)」草稿。只存草稿，不发表。"""
    payload = {
        "articles": [
            {
                "article_type": "newspic",
                "title": title,
                "content": desc or "",
                "need_open_comment": 0,
                "only_fans_can_comment": 0,
                "image_info": {"image_list": [{"image_media_id": m} for m in media_ids]},
            }
        ]
    }
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    j = _call(
        "%s/draft/add?access_token=%s" % (API, token),
        data=data,
        headers={"Content-Type": "application/json"},
    )
    return j["media_id"]


def get_draft(token, media_id):
    """回读草稿详情。注意：draft/get 是 POST（GET 会报 errcode 43002 require POST method）。"""
    q = urllib.parse.urlencode({"access_token": token})
    data = json.dumps({"media_id": media_id}).encode("utf-8")
    return _call(
        "%s/draft/get?%s" % (API, q),
        data=data,
        headers={"Content-Type": "application/json"},
    )


def batchget(token, offset=0, count=10):
    q = urllib.parse.urlencode({"access_token": token})
    data = json.dumps({"offset": offset, "count": count, "no_content": 1}).encode("utf-8")
    j = _call(
        "%s/draft/batchget?%s" % (API, q),
        data=data,
        headers={"Content-Type": "application/json"},
    )
    return j.get("item", []) or []


def main():
    ap = argparse.ArgumentParser(
        description="公众号贴图草稿 · 官方 API 路线（只存草稿，不发表）"
    )
    ap.add_argument("--mode", choices=["token", "batchget", "draft"], default="token",
                    help="token=只验密钥与白名单；batchget=列草稿看 article_type；draft=建草稿")
    ap.add_argument("--appid-var", default="WECHAT_APPID", help="存放 AppID 的环境变量名")
    ap.add_argument("--secret-var", default="WECHAT_APPSECRET", help="存放 AppSecret 的环境变量名")
    ap.add_argument("--images", nargs="+", help="mode=draft 时的图片路径（按此顺序）")
    ap.add_argument("--title", default="", help="mode=draft 时的标题")
    ap.add_argument("--desc", default="", help="mode=draft 时的描述/文案")
    ap.add_argument("--out", default="", help="结果 JSON 输出路径")
    a = ap.parse_args()

    appid = _read_env(a.appid_var)
    secret = _read_env(a.secret_var)

    try:
        token, expires = get_token(appid, secret)
    except ApiError as e:
        print("[FAIL] 取 access_token 失败：%s" % e, file=sys.stderr)
        return 2

    result = {
        "ok": True,
        "mode": a.mode,
        "appid_tail": appid[-6:] if len(appid) >= 6 else appid,
        "access_token_masked": _mask(token),
        "token_expires_in": expires,
    }
    print("[OK] access_token 获取成功：%s（有效期 %s 秒）" % (_mask(token), expires))
    print("     AppID 尾号：%s" % result["appid_tail"])

    if a.mode == "batchget":
        items = batchget(token)
        rows = []
        for it in items:
            # article_type / title 在 content.news_item[0] 里，不在顶层
            news_item = (it.get("content") or {}).get("news_item") or [{}]
            first = news_item[0] if news_item else {}
            rows.append(
                {
                    "media_id": it.get("media_id"),
                    "update_time": it.get("update_time"),
                    "article_type": first.get("article_type"),
                    "title": first.get("title"),
                    "image_count": len(
                        (first.get("image_info") or {}).get("image_list") or []
                    ),
                }
            )
        result["drafts"] = rows
        print("[INFO] 草稿箱最近 %d 条：" % len(rows))
        for r in rows:
            print("       type=%-10s 图数=%-3s title=%-24s media_id=%s"
                  % (r.get("article_type"), r.get("image_count"),
                     (r.get("title") or "")[:24], r.get("media_id")))

    elif a.mode == "draft":
        if not a.images:
            print("[FAIL] mode=draft 需要 --images", file=sys.stderr)
            return 3
        if not a.title:
            print("[FAIL] mode=draft 需要 --title", file=sys.stderr)
            return 3
        if len(a.title) > 32:
            print("[WARN] 标题超过官方 32 字上限", file=sys.stderr)
        media_ids = []
        for p in a.images:
            if not os.path.isfile(p):
                print("[FAIL] 图片不存在：%s" % p, file=sys.stderr)
                return 3
            mid = upload_image(token, p)
            media_ids.append(mid)
            print("[OK] 已上传永久素材：%s -> media_id=%s" % (os.path.basename(p), mid))
        draft_id = add_draft(token, a.title, a.desc, media_ids)
        print("[OK] 草稿已创建 media_id=%s（**只存草稿，未发表**）" % draft_id)
        back = get_draft(token, draft_id)
        arts = (back.get("news_item") or [{}])
        result["draft_media_id"] = draft_id
        result["verified"] = {
            "article_type": arts[0].get("article_type"),
            "title": arts[0].get("title"),
            "image_count": len(arts[0].get("image_info", {}).get("image_list", []) or []),
        }
        print("[核验] 回读结果：%s" % json.dumps(result["verified"], ensure_ascii=False))

    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        print("[INFO] 结果已写入 %s" % a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
