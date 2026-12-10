# xhs-poster-to-wechat

**小红书配图 → 微信公众号贴图草稿**，一条可复现的闭环。

[English](#english) · [中文](#中文)

---

## 中文

### 它解决什么问题

图像模型直接画中文，几乎必出乱码（实测 `image-01` 把「不必每天都赢」画成错字）。
而很多中文排版工具又会把画面塞满大字、丢掉照片本身。

这个技能把两件事拆开：

- **生图模型只出无文字底图** —— 人物、光线、构图全部交给模型；
- **中文一律本地排版** —— Chrome headless 渲染 HTML，字体、字号、留白、描边全部可控，改文案只要几秒，不用重新生图。

产出的 1120×1504 图片可以直接做成微信公众号的「贴图文章」草稿 —— **不需要 AppID / AppSecret**，用你已登录的 Chrome 即可。

### 核心流程

```
提示词 ──▶ image-01 出无文字底图
                │
                ▼
          本地排版加中文 ──▶ 1120×1504 PNG ──▶ read_image 目视验收
                                                        │
                                                        ▼
                                  CDP 驱动已登录 Chrome ──▶ 公众号贴图草稿
```

### 安装

把整个目录放进你的 skills 目录即可：

| 环境 | 路径 |
|---|---|
| DSH / QwenWork（Windows） | `%USERPROFILE%\.dsh\skills\xhs-poster-to-wechat\` |
| Claude Code | `.claude\skills\xhs-poster-to-wechat\` |

依赖：

- Python 3.10+
- Chrome（排版与发稿都用它；用 `CHROME_BIN` 指定路径可覆盖自动探测）
- MiniMax `image-01` API key（出底图用，脚本从环境变量或 Windows 注册表 `HKCU\Environment` 读取，永不打印 key）

### 快速开始

**1. 出底图（不要在提示词里要求画中文）**

```bash
python scripts/minimax_image.py \
  --prompt "一位女性站在落地窗前，清晨侧逆光，无任何文字，构图顶部留白" \
  --aspect 3:4 --model image-01 --out bg.jpg
```

**2. 排中文**

```bash
python scripts/render_poster.py bg.jpg "不必每天都赢" "示例落款" out.png
```

**3. 目视验收**（用你的 Agent 的图片读取工具看图，确认无错字、无截断、不压脸）

**4. 存公众号贴图草稿**

```bash
# 先用带 CDP 端口的 Chrome 打开 https://mp.weixin.qq.com 并扫码登录
python scripts/mp_publish.py --title "情绪会过去，别急着判自己" --desc "简短描述" --images out1.png out2.png
```

脚本默认**只存草稿，不群发**。

### 目录结构

```
xhs-poster-to-wechat/
├── SKILL.md                    # 技能主入口
├── .skill-metadata.yaml        # 推荐查询（中英）
├── scripts/
│   ├── minimax_image.py        # image-01 直连生图
│   ├── render_poster.py        # 本地中文排版 → 1120×1504
│   ├── mp_publish.py           # 上传 → 注入 → 存草稿 → 核验
│   ├── mp_verify.py            # 核验指定草稿
│   └── ...                     # CDP 辅助脚本
└── references/
    ├── wechat-tietu-api.md     # 微信贴图内部 API 原理与踩坑
    ├── image01-notes.md        # image-01 参数与坑
    └── poster-layout.md        # 排版参数表
```

### 可搭配的第三方技能

本仓库**只包含自研脚本**，不打包任何第三方技能。若你想要更完整的配套，可另行安装：

- 小红书爆款选题 / 数据洞察
- 小红书文案与钩子评分
- 通用社交卡片图生成

它们各有自己的许可协议，请从各自来源安装。

### 合规提示

- 图文里不要出现微信号、QQ、加群等站外导流信息（改成「评论区扣 1」）。
- 避免「最」「第一」「绝对有效」等绝对化用语。
- 贴图默认只存草稿，群发请自行确认后再操作。

### License

MIT，见 [LICENSE](LICENSE)。

---

## English

### What it solves

Image models render Chinese text wrong — in practice, `image-01` turned 「不必每天都赢」 into garbled characters.
Other typography tools then bury the photo under oversized headline text.

This skill splits the job in two:

- **The image model only produces text-free backgrounds** — subject, light, composition.
- **All Chinese is typeset locally** — Chrome headless renders HTML, so font, size, whitespace and stroke are fully controlled. Rewording takes seconds and never requires regenerating the image.

The resulting 1120×1504 images can be published as a WeChat Official Account image post (「贴图文章」) draft — **no AppID or AppSecret required**, just a Chrome you are already logged in to.

### Pipeline

```
prompt ──▶ image-01 text-free background
                │
                ▼
        local Chinese typesetting ──▶ 1120×1504 PNG ──▶ visual check
                                                          │
                                                          ▼
                            CDP-driven logged-in Chrome ──▶ WeChat draft
```

### Install

Copy this directory into your skills folder:

| Environment | Path |
|---|---|
| DSH / QwenWork (Windows) | `%USERPROFILE%\.dsh\skills\xhs-poster-to-wechat\` |
| Claude Code | `.claude\skills\xhs-poster-to-wechat\` |

Requirements: Python 3.10+, Chrome (set `CHROME_BIN` to override auto-detection), and a MiniMax `image-01` API key for background generation (read from the environment or `HKCU\Environment`; the script never prints it).

### Quick start

```bash
# 1. background only — never ask the model to draw Chinese
python scripts/minimax_image.py --prompt "..." --aspect 3:4 --model image-01 --out bg.jpg

# 2. typeset Chinese locally
python scripts/render_poster.py bg.jpg "Your title" "Footer" out.png

# 3. visually verify the output image

# 4. save a WeChat image-post draft (logged-in Chrome with --remote-debugging-port)
python scripts/mp_publish.py --title "Title" --desc "Short description" --images out1.png out2.png
```

Draft only by default — publishing requires an explicit flag.

### License

MIT — see [LICENSE](LICENSE).
