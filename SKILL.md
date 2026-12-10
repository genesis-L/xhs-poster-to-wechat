---
name: xhs-poster-to-wechat
name_en: XHS Poster to WeChat
name_zh: 小红书配图到公众号贴图
description: Produce Xiaohongshu (RedNote) poster images with Chinese typography rendered locally over text-free AI-generated backgrounds, then publish them as a WeChat Official Account "tietu" (image post) draft via a logged-in Chrome CDP session, without AppID/AppSecret. Use when the user asks for 小红书配图, 小红书海报, 公众号贴图, 贴图文章, WeChat image post draft, or a poster that must contain correct Chinese text.
description_en: Produce Xiaohongshu poster images with Chinese typography rendered locally over text-free AI-generated backgrounds, then publish them as a WeChat Official Account image-post draft via a logged-in Chrome CDP session, without AppID/AppSecret. Use when the user asks for 小红书配图, 公众号贴图, WeChat image post draft, or a poster that must contain correct Chinese text.
description_zh: 用 AI 出无文字底图 + 本地 Chrome 精确排版中文，产出小红书配图/海报，并通过已登录 Chrome 的 CDP 驱动把图片做成微信公众号「贴图文章」草稿（不需要 AppID/AppSecret）。当用户要做小红书配图、海报、公众号贴图、贴图文章草稿时使用。
argument-hint: Attach a background image or prompt, and give a title and output path
argument-hint-en: Attach a background image or prompt, and give a title and output path
argument-hint-zh: 附上底图或提示词，并给出标题与输出路径
user-invocable: true
---

# 小红书配图 → 公众号贴图

## 核心原则（先读这一节，能省掉 80% 的返工）

1. **生图模型只出无文字底图。** 图像模型直接写中文几乎必出乱码（实测：image-01 把「不必每天都赢」画成错字）。中文一律由本地排版器渲染。
2. **排版与出图分离。** 底图可以换，文案可以改；文案写错了只重排一次（秒级），不必重新生图。
3. **每一张图都要目视验收。** 模型不知道自己在画错字，必须 `read_image` 看一眼：中文是否正确、是否截断、是否压脸。
4. **贴图文章只存草稿，不群发。** 群发必须由用户在对话中明确要求。

## 依赖

| 用途 | 依赖 | 说明 |
|---|---|---|
| 出底图 | MiniMax `image-01` API key | 从环境变量或 Windows 注册表 `HKCU\Environment` 读取，脚本永不打印 key |
| 排版 | Chrome（headless） | 用 `CHROME_BIN` 指定，或自动探测常见安装位置 |
| 发贴图草稿 | 已登录的 Chrome + CDP 端口 | 默认 9444，用 `MP_CDP_PORT` 覆盖 |
| 发贴图草稿（官方 API 路线，可选） | 公众号 AppID + AppSecret + API IP 白名单 | 不用浏览器、不用扫码登录，见「配置 ⑤」 |

## 配置（社区用户必读，踩坑集中在这）

### ① Python 依赖

```bash
pip install -r requirements.txt      # 只有 websockets 一个
```

只有「发公众号草稿」这一步需要它。**只做本地排版出图 → 零 pip 依赖**，Python 标准库就够。

### ② Chrome

- 排版：脚本自动探测常见安装路径；找不到就用 `CHROME_BIN` 指定。
- 发稿：**必须用带调试端口的 Chrome**，见下。

### ③ 微信公众号账号（扫码登录）

**不需要 MCP 服务器，也不需要 AppID / AppSecret。**

**Step 1 — 用独立 profile 起一个带调试端口的 Chrome**

> ⚠️ **Chrome 136+ 的硬限制**：在**默认**用户数据目录上，`--remote-debugging-port` 会被直接忽略，端口根本不开。
> 必须同时指定 `--user-data-dir` 指向一个**独立目录**。（[Chrome 官方公告](https://developer.chrome.com/blog/remote-debugging-port)）

Windows（PowerShell）：

```powershell
$chrome = "$env:LOCALAPPDATA\Google\Chrome\Application\chrome.exe"
& $chrome --remote-debugging-port=9444 --user-data-dir="$env:USERPROFILE\chrome-debug-profile" https://mp.weixin.qq.com
```

macOS / Linux：

```bash
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
  --remote-debugging-port=9444 \
  --user-data-dir="$HOME/chrome-debug-profile" \
  https://mp.weixin.qq.com
```

端口不是 9444 就设环境变量 `MP_CDP_PORT`。
独立 profile 第一次是干净的，**扫码只需做一次**，之后登录态一直留着。

**Step 2 — 扫码登录**

用你的公众号账号（订阅号/服务号，能发图片消息即可）扫码登录 mp.weixin.qq.com。

**Step 3 — 验证登录态**

```bash
python scripts/mp_cdp.py --list
```

看到 `mp.weixin.qq.com/...` 的标签页就说明通了。token 每次运行时从当前页面 URL 解析，不用你管。

### ④ MiniMax API key（只在要 AI 出底图时需要）

```bash
export MINIMAX_API_KEY=sk-...        # 或 Windows 注册表 HKCU\Environment
```

只做**本地排版**（已有底图加中文）→ 完全不需要这个。
脚本从环境变量或注册表读取，**永不打印 key**。

### ⑤ （可选）官方 API 路线：公众号密钥 + API IP 白名单

上面第 ③ 步是**默认路线**（浏览器 + 扫码，零密钥）。
如果你想**不开浏览器、不扫码登录**，改走微信官方服务端 API，则要多配两件事：

**⑤-1 拿 AppID / AppSecret**

| 入口 | 路径 |
|---|---|
| 微信开放平台 | [developers.weixin.qq.com/platform/](https://developers.weixin.qq.com/platform/) → 管理员扫码登录 → 「我的业务」→「公众号 / 服务号」→「基础信息」；AppSecret 在「开发密钥」启用 / 重置 |
| 公众号后台 | [mp.weixin.qq.com](https://mp.weixin.qq.com) → 「设置与开发」→「基本配置」→「公众号开发信息」 |

AppSecret 只在生成时可见一次，忘了只能重置。

**⑤-2 把本机公网 IP 加进 API IP 白名单**（**最容易漏，漏了必报 40164**）

- **入口**：[mp.weixin.qq.com](https://mp.weixin.qq.com) →「设置与开发」→「基本配置」
  → 页面下方「IP 白名单」→「配置」→ 填 IP →**管理员扫码确认保存**
- **填什么**：**这台机器的公网出口 IPv4**（不是 192.168.x.x 内网地址）。查法：

  ```bash
  curl ifconfig.me                        # macOS / Linux
  (Invoke-WebRequest ipinfo.io/ip).Content # Windows PowerShell
  ```

  纯 IPv4，一行一个，多个用回车分隔（不要用逗号连写）。
- **注意**：家宽 / 移动网络 IP 是**动态的**，换网络要回来改。固定 IP 的服务器没这问题。

**⑤-3 放进环境变量**

```bash
export WECHAT_APPID=wx...
export WECHAT_APPSECRET=...
```

Windows 也可写进注册表 `HKCU\Environment`。脚本**永不打印密钥与完整 access_token**。

**⑤-4 跑官方 API 路线**

```bash
python scripts/mp_draft_api.py --mode token     # 先验密钥 + 白名单；不通就别往下走
python scripts/mp_draft_api.py --mode batchget  # 列草稿箱，看每条的 article_type
python scripts/mp_draft_api.py --mode draft \
  --images out1.png out2.png --title "标题" --desc "描述"
```

**只存草稿，不发表。** 官方接口口径见
[references/wechat-official-api.md](references/wechat-official-api.md)。

## 工作流

### 第 1 步 · 出无文字底图

```bash
python scripts/minimax_image.py \
  --prompt "一位女性站在落地窗前，清晨侧逆光，无任何文字，构图留出顶部空白" \
  --aspect 3:4 --model image-01 --out bg.jpg
```

多张图要保持同一个人物时，用第一张的成图作为 `--ref-image` 传进去，并指定 `--ref-type character`：

```bash
python scripts/minimax_image.py --prompt "..." --aspect 3:4 \
  --ref-image ref.png --ref-type character --out bg2.jpg
```

参数细节与已知坑见 [references/image01-notes.md](references/image01-notes.md)。

### 第 2 步 · 本地排版中文

```bash
python scripts/render_poster.py bg.jpg "不必每天都赢" "示例落款" out.png
```

默认输出 **1120×1504**（微信贴图建议尺寸，首图自动作封面）。可调参数：

| 参数 | 默认 | 含义 |
|---|---|---|
| `title_px` | 92 | 主标题字号 |
| `title_top` | 90 | 标题块顶部留白（px） |
| `veil` | 0.20 | 顶部白色渐变遮罩高度比例 |
| `width` | 900 | 标题块最大宽度（px） |
| `title_color` | `#2c2c2c` | 主标题颜色 |
| `foot_color` | `#4a4a4a` | 落款颜色 |
| `bar` | 26 | 标题下方短线间距（px） |
| `foot_top` | 1391 | 落款块顶部位置（px） |

排版口径（字号/留白/描边参数表）见 [references/poster-layout.md](references/poster-layout.md)。

### 第 3 步 · 目视验收（不可跳过）

对每张成图调用 `read_image`，逐项确认：

- [ ] 中文字形正确，没有错字/异体字/缺笔画
- [ ] 文字没有超出画布被截断
- [ ] 标题没有压住人脸或主体
- [ ] 深色底图上的文字仍然清晰（排版器自带浅色多重描边 + 投影兜底）

不通过 → 调参数重排（不要重新生图）。

### 第 4 步 · 写入公众号贴图草稿

前置：先用带 CDP 端口的 Chrome 打开 <https://mp.weixin.qq.com> 并扫码登录。

```bash
# 上传图片 → 取 file_id → 注入编辑器 → 填标题描述 → 存草稿 → 自动核验
python scripts/mp_publish.py --title "情绪会过去，别急着判自己" --desc "简短描述" --images "out1.png" "out2.png"
```

脚本会打印 `appmsgid`，并自动跑一次四项核验（标题非空 / 描述非空 / 图片数一致 / 类型 type=77）。

单独核验某个草稿：

```bash
python scripts/mp_verify.py --appmsgid=<APPMSGID>
```

CDP 连接与微信内部 API 原理、踩坑见 [references/wechat-tietu-api.md](references/wechat-tietu-api.md)。

**另一条路（官方 API）**：不想开浏览器就用 `scripts/mp_draft_api.py`，
前置条件见上面「配置 ⑤」。

### 第 5 步 · 交付

把成图路径、草稿 appmsgid（或 media_id）、标题、描述一并报告给用户，并明确说明「已存草稿，未群发」。

## 合规红线

- 图文里**不得**出现微信号、QQ、加群、"私我"外链等站外导流；改成「评论区扣 1」。
- **不得**使用「最」「第一」「国家级」「绝对有效」等绝对化用语。
- 贴图默认只存草稿；群发需要用户明确要求。
- 不要把他人有版权的角色设定或实拍素材放进仓库或示例。

## 脚本清单

| 脚本 | 作用 |
|---|---|
| `scripts/minimax_image.py` | MiniMax image-01 直连生图（支持 subject_reference 锁人物一致） |
| `scripts/render_poster.py` | 底图 + 中文 → 1120×1504 贴图配图（Chrome headless 渲染） |
| `scripts/mp_publish.py` | 一条命令完成上传 → 注入 → 存草稿 → 核验（浏览器 CDP 路线） |
| `scripts/mp_verify.py` | 打开指定草稿并核验标题/描述/图片数/类型 |
| `scripts/mp_upload.py` | 仅上传素材到素材库并回传 file_id |
| `scripts/mp_save.py` | 仅点「保存为草稿」并监听 XHR 取 appmsgid |
| `scripts/mp_drafts.py` | 列出草稿箱里的最近草稿 |
| `scripts/mp_cdp.py` | CDP 公共库（连接、取 token、跑 JS） |
| `scripts/mp_api_probe.py` | 在指定 mp.weixin 标签页上下文内执行 JS |
| `scripts/mp_click.py` | 模拟点击辅助 |
| `scripts/mp_type.py` | 模拟输入辅助 |
| `scripts/mp_draft_api.py` | **官方 API 路线**：验密钥与 IP 白名单 / 列草稿 / 建 newspic 草稿 + 回读核验（只存草稿） |

## 参考资料

- [references/wechat-tietu-api.md](references/wechat-tietu-api.md) — 微信贴图内部 API 原理与踩坑
- [references/wechat-official-api.md](references/wechat-official-api.md) — 官方 API 口径：字段、限额、错误码、IP 白名单
- [references/image01-notes.md](references/image01-notes.md) — image-01 参数、坑与验收口径
- [references/poster-layout.md](references/poster-layout.md) — 排版规范参数表
