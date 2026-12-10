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

图像模型直接画中文，几乎必出乱码（实测会把「写给今天的自己」画成错字）。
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

<details>
<summary>如果你更想用「官方 API」路线（不用浏览器、不用扫码登录）—— 点这里看必配步骤</summary>

官方 API 路线不需要开浏览器，但要**多两件事**：公众号密钥 + **API IP 白名单**。
这一段是社区用户最容易卡住的地方，按下面的顺序配。

**① 拿 AppID / AppSecret**

两个入口都行：

| 入口 | 路径 |
|---|---|
| 微信开放平台 | [developers.weixin.qq.com/platform/](https://developers.weixin.qq.com/platform/) → 管理员扫码登录 → 「我的业务」→「公众号 / 服务号」→「基础信息」→ AppID；AppSecret 在「开发密钥」里启用 / 重置 |
| 公众号后台 | [mp.weixin.qq.com](https://mp.weixin.qq.com) → 「设置与开发」→「基本配置」→「公众号开发信息」 |

> AppSecret **只在生成时可见一次**，忘了只能重置。

**② 把本机公网 IP 加进 API IP 白名单**（**最容易漏的一步**）

微信只允许白名单里的 IP 调用接口。没配就直接报
`errcode 40164 invalid ip xxx, not in whitelist`。

- **在哪里配**：[mp.weixin.qq.com](https://mp.weixin.qq.com) → 「设置与开发」→「基本配置」
  → 页面下方「IP 白名单」→ 点「配置」→ 填 IP → **管理员扫码确认保存**
- **填什么**：**你自己这台电脑的公网出口 IP**（不是 192.168.x.x 这种内网地址）。
  在电脑上查（任选一条）：

  ```bash
  curl ifconfig.me      # macOS / Linux
  curl ipinfo.io/ip     # 或 Windows PowerShell: (Invoke-WebRequest ipinfo.io/ip).Content
  ```

  填的是**纯 IPv4**（不是 192.168.x.x 内网地址），一行一个，多个之间用回车分隔（不要用逗号连写）。

> ⚠️ 家宽 / 移动网络的 IP 是**动态的**，换网络后会变，变了要回来改一次。
> 用固定 IP 的服务器就没这问题。

**③ 放进环境变量**

```bash
export WECHAT_APPID=wx...
export WECHAT_APPSECRET=...
```

Windows 也可写进注册表 `HKCU\Environment`。脚本从环境变量读取，**永不打印密钥**。

**④ 跑起来**

```bash
python scripts/mp_draft_api.py --mode token     # 先验密钥 + 白名单，通了再往下
python scripts/mp_draft_api.py --mode batchget  # 看草稿箱现状
python scripts/mp_draft_api.py --mode draft --images "配图目录/1.png" "配图目录/2.png" --title "标题" --desc "描述"
```

官方 API 路线**只存草稿**，不发表。详见 [SKILL.md](SKILL.md) 与
[references/wechat-official-api.md](references/wechat-official-api.md)。

</details>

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

There is also an **official-API route** (no browser, no QR login) that additionally needs the account's AppID/AppSecret and your machine's public IP added to the account's **IP whitelist** (Settings & Development → Basic Configuration → IP whitelist). See [SKILL.md](SKILL.md).

### License

MIT — see [LICENSE](LICENSE).
