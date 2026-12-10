# xhs-poster-to-wechat

> **一句话生成小红书笔记和配图。**
> 配图由 MiniMax `image-01` 生成，每张约 **2.5 分钱**；顺手还能把配图存进微信公众号「贴图文章」草稿箱。

`MIT` · `Python 3.10+` · `Windows / macOS / Linux`

[English](#english) · [中文](#中文)

---

## 中文

### 这是什么

一个 Agent 技能包。你对 AI 说一句话，它就给你一套能直接发的小红书图文：

- **笔记** —— 标题、正文、分层标签、互动引导
- **配图** —— 风格统一的多张图，尺寸适配小红书
- **（可选）公众号草稿** —— 把配图存进微信公众号「贴图文章」草稿箱，**不群发**

### 你说一句话，它给什么

| 你说 | 它给你 |
|---|---|
| 「写一篇关于{主题}的小红书笔记，配 3 张图」 | 标题 5 选 + 正文 + 标签 + 3 张配图 |
| 「风格换成{某风格}」 | 保持人物一致、只换画面氛围的新图 |
| 「图上的字改成{新文案}」 | 秒级重排，**不重新出图、不额外花钱** |
| 「做成公众号贴图草稿」 | 草稿进箱，你确认后自己发 |

### 为什么图里的中文不会错

图像模型直接画中文，几乎必出乱码（实测会把「不必每天都赢」画成错字）。
这个技能把两件事拆开：**模型只负责画画面，中文由本地精确排版**。

所以：

- 中文逐字正确，不会出现错字、缺笔画
- 文字大小、位置、留白完全可控，不会糊成一团
- 改一句文案只要几秒，**不用重新出图**（省钱）

### 怎么用

**第 1 步 · 装好**

把整个目录复制到你的 skills 目录：

| 环境 | 路径 |
|---|---|
| DSH / QwenWork（Windows） | `%USERPROFILE%\.dsh\skills\xhs-poster-to-wechat\` |
| Claude Code | `.claude\skills\xhs-poster-to-wechat\` |

再装一个依赖（只有存公众号草稿才用得到）：

```bash
pip install -r requirements.txt
```

**第 2 步 · 配一个出图 key**

出图走 MiniMax 官方接口，需要一个 API key：

```bash
export MINIMAX_API_KEY=sk-...
```

Windows 上也可以写进注册表 `HKCU\Environment`。脚本从环境变量读取，**永不打印 key**。
**只写文案不出图的话，这一步可以跳过。**

**第 3 步 · 说一句话**

> 「写一篇关于{主题}的小红书笔记，配 3 张图，风格{要求}。」

剩下的它自己走完。产物会给你路径，你直接看图；不满意就说「图 2 换成暖色调」「标题改短一点」，它照改。

**第 4 步 ·（可选）存进公众号草稿箱**

需要一个**微信公众号账号**（订阅号或服务号都行，能发图片消息即可）。
在登录状态下执行，它会把配图存成「贴图文章」草稿，**默认不群发**。

> 不需要 AppID / AppSecret，也不需要配 MCP 服务器。

### 成本

| 项目 | 花费 |
|---|---|
| 出 1 张配图（MiniMax `image-01`） | ≈ **¥0.025**（2.5 分） |
| 一次 3 张图的笔记 | ≈ **¥0.075**（7.5 分） |
| 只写文案，不出图 | **¥0** |
| 排版、存草稿 | **¥0**（本地跑，不调接口） |

图越少越便宜；改文案重排不重复计费。

### 装好还需要什么

| 需要 | 干什么用 | 没有会怎样 |
|---|---|---|
| Python 3.10+ | 跑起来 | — |
| MiniMax API key | 出图 | 只写文案也行 |
| Chrome | 排版 + 存公众号草稿 | 脚本自动找；也可 `CHROME_BIN` 指定 |
| 微信公众号账号 | 存草稿 | 跳过发稿那步即可 |

> 社区用户最常踩的坑：Chrome 136 以后，用**默认**用户目录启动会**忽略调试端口**，
> 要存公众号草稿必须给 Chrome 一个**独立的数据目录**。具体命令见 [SKILL.md](SKILL.md) 的「配置」小节。

### 可以搭配的其它技能（可选）

本仓库**只包含自研脚本，不打包任何第三方技能** —— 上面这些功能不装任何东西也能完整跑通。
下面这些是上游的「选题 / 文案 / 卡片图」环节，装不装都不影响主流程：

| 技能 | 来源 | 许可证 |
|---|---|---|
| baoyu-xhs-images | [JimLiu/baoyu-skills](https://github.com/JimLiu/baoyu-skills) | MIT |
| guizang-social-card-skill | [op7418/guizang-social-card-skill](https://github.com/op7418/guizang-social-card-skill) | AGPL-3.0 ⚠ 有传染性，建议只在你自己的项目里用 |

> 另有几个技能（如某个爆款选题探测器）上游接口已失效，不在此推荐。

### 合规提示

- 图文里不要出现微信号、QQ、加群等**站外导流**信息（改成「评论区扣 1」）。
- 避免「最」「第一」「绝对有效」等**绝对化用语**（《广告法》）。
- 公众号贴图默认**只存草稿**，群发请自行确认后再操作。
- 本项目不代运营、不碰你的账号密码、不自动群发。

### License

MIT，见 [LICENSE](LICENSE)。

---

## English

### What it does

**Generate a Xiaohongshu (RedNote) post — caption and images — from a single instruction.**

- **Caption**: title options, body, layered hashtags, engagement prompt
- **Images**: consistent style, sized for Xiaohongshu, generated with MiniMax `image-01`
- **(Optional) WeChat draft**: file the images into a WeChat Official Account image-post draft — **never mass-sent**

Images cost about **¥0.025 each** (a 3-image post ≈ ¥0.075). Rewording costs nothing extra.

### Why the Chinese text is always correct

Image models render Chinese wrong in practice. This skill splits the job: the model only paints the picture, all Chinese is typeset locally and precisely. So no wrong characters, full control of size and whitespace, and rewording takes seconds without regenerating anything.

### Install

Copy this directory into your skills folder (DSH/QwenWork: `%USERPROFILE%\.dsh\skills\xhs-poster-to-wechat\`; Claude Code: `.claude\skills\xhs-poster-to-wechat\`), then:

```bash
pip install -r requirements.txt
export MINIMAX_API_KEY=sk-...
```

`MINIMAX_API_KEY` is only needed for AI-generated images. Chrome is needed for typesetting and for WeChat drafts.

### Use it

> "Write a Xiaohongshu post about {topic} with 3 images in {style}."

Optionally, with a WeChat Official Account logged in, the images can be saved as an image-post draft. No AppID/AppSecret, no MCP server.

### License

MIT — see [LICENSE](LICENSE).
