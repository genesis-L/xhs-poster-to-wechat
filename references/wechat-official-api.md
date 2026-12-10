# 微信开放平台 · 公众号贴图草稿官方 API 权威口径

> 采集时间：2026-12-10　来源：微信开放文档（官方）
> 官方文档地址已迁移，旧链接 404，新入口见文末「出处」。

## 一、接口清单（官方）

草稿管理（公众号 · 服务号 都有）：

| 接口 | 路径 |
|---|---|
| 新增草稿 | `/cgi-bin/draft/add` |
| 更新草稿 | `/cgi-bin/draft/update` |
| 获取草稿列表 | `/cgi-bin/draft/batchget` |
| 获取草稿详情 | `/cgi-bin/draft/get`（**POST**，GET 会报 `errcode 43002 require POST method`） |
| 草稿箱总数 | `/cgi-bin/draft/count` |
| 删除草稿 | `/cgi-bin/draft/delete` |
| 草稿箱开关设置 | `/cgi-bin/draft/switch` |

素材（图片消息必需）：

| 接口 | 路径 |
|---|---|
| 上传永久素材 | `/cgi-bin/material/add_material?type=image` |

## 二、`draft/add` 关键字段

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `article_type` | string | 否 | **只有 `news`（图文消息）和 `newspic`（图片消息）**；不填默认 `news` |
| `title` | string | 是 | ≤ 32 字 |
| `author` | string | 否 | ≤ 16 字 |
| `digest` | string | 否 | 摘要，总长度 ≤ 120 字（2026-07-14 起与 mp 端 120 字对齐） |
| `content` | string | 是 | 图文支持 HTML；**图片消息仅支持纯文本和部分特殊功能标签**（如商品，≤50 个） |
| `thumb_media_id` | string | 条件 | `article_type=news` 时必填，必须是**永久 MediaID** |
| `image_info` | object | `newspic` 时必填 | `image_list` 里每项 `image_media_id`，**必须是永久 MediaID** |
| `image_list` | objarray | 是 | **图片最多 20 张，首张图片即为封面图** |
| `cover_info` | object | 否 | 封面裁剪；`news` 仅支持 `2.35_1`/`1_1`，`newspic` 支持 `1_1`/`16_9`/`2.35_1` |
| `need_open_comment` | number | 否 | 0 不开 / 1 开 |
| `only_fans_can_comment` | number | 否 | 0 所有人 / 1 仅粉丝 |

返回：`{"media_id": "MEDIA_ID"}`（草稿的 media_id，**不是**后台网页 URL 里的 appmsgid）。

## 三、适用范围与额度（官方原文）

**适用范围**：`draft/add` — 公众号 ✔ / 服务号 ✔。
（其他未明确声明的账号类型不可调用。）

接口所属权限集 id：**11、100**（第三方平台代商家调用时需授权其中之一）。

每日限额（新建注册账号口径，实际以开发者中心页面为准）：

| 接口 | 每日限额 |
|---|---|
| 获取 access_token | 2000 |
| 草稿箱 - 新建草稿 | 1000 |
| 草稿箱 - 获取草稿 | 500 |
| 草稿箱 - 获取草稿列表 | 1000 |
| 草稿箱 - 删除草稿 | 1000 |
| 发布能力 - 发布接口 | 100 |

测试号额度另算（access_token 200、草稿类接口不在测试号清单内）。

## 四、调用前置

1. **服务端调用**：官方原文「接口应在服务器端调用，不可在前端（小程序、网页、APP等）直接调用」。
   本地 Python 脚本不属于「网页前端」，但**未在生产环境验证过**（见「未核实」）。
2. **IP 白名单**：调用方 IP 必须加进「设置与开发 → 基本配置 → IP 白名单」，
   否则 `errcode 40164 invalid ip xxx, not in whitelist`。
   - **入口**：`mp.weixin.qq.com` →「设置与开发」→「基本配置」→ 页面下方「IP 白名单」→「配置」
     → 填**本机公网出口 IPv4** → **管理员扫码确认保存**
   - 查本机公网 IP：`curl ifconfig.me` 或 `curl ipinfo.io/ip`
   - 填的是**纯 IPv4**（不是 192.168.x.x 内网地址），一行一个，多个用回车分隔，不要用逗号连写
   - 家宽 / 移动网络 IP 是**动态的**，换网络后要回来改；固定 IP 的服务器没这问题
   - ⏱ **生效有延迟**：实测从报错到通过跨了 4 分钟以上。**加完白名单等几分钟再重试**，
     别误以为是自己配错了
   - AppID / AppSecret 可从微信开放平台（`developers.weixin.qq.com/platform/` → 我的业务 →
     公众号/服务号 → 基础信息）取，或公众号后台「设置与开发」→「基本配置」
3. **access_token**：2 小时有效（`expires_in` 7200），过期重取。

## 五、错误码

| errcode | 含义 |
|---|---|
| 40013 | AppID 不正确 |
| 40125 | AppSecret 不正确 |
| 40164 | IP 不在白名单 |
| 48001 | 该接口无权限（账号类型/认证状态） |
| 41001 | 缺少 access_token |
| 45009 | api freq out of limit |
| 41002 | 缺少 media_id |
| 43002 | 请求方法不对（如 draft/get 用 GET） |

## 六、官方 API 与后台内部接口的关系（**已核实**）

- 后台网页内部接口：`/cgi-bin/operate_appmsg?sub=create&type=77`，`type=77 + createType=8` = 贴图文章。
  这是**网页后台自己用的**接口，不是开放平台 API。
- 官方 API 只有 `news` / `newspic` 两种 `article_type`，**没有** `type=77` 这个值。
- ✅ **已核实（2026-12-10 实测）**：用 `draft/batchget` 列出后台已建的贴图草稿，
  三条 CDP 路线产出的贴图文章 `article_type` 全是 **`newspic`**（图数 3 / 7 / 2 正确），
  而普通图文是 `news`。
  ⇒ **官方 API 的 `newspic` 与后台 `type=77` 贴图文章是同一类文章**，两条路线产出等价。

### 实测踩过的坑

1. **`draft/get` 是 POST**，用 GET 会报 `errcode 43002 require POST method`。
2. **`batchget` 返回的 `article_type` / `title` / `image_info` 在 `content.news_item[0]` 里**，
   不在顶层 —— 取错位置会全读成 `None`。
3. **`40164` 报错里的 IP 与实际出口 IP 一致时，别怀疑 IP**，去查白名单有没有真的保存、生效了没。

## 七、与浏览器路线的取舍

| | 官方 API（本技能） | 浏览器 CDP（`mp_publish.py`） |
|---|---|---|
| 浏览器 | 不需要 | 需要（Chrome 136+ 必须独立 user-data-dir） |
| 扫码 | 不需要 | 需要，登录态会过期 |
| 密钥 | AppID + AppSecret | 无 |
| IP 白名单 | 需要 | 无 |
| 抗 IP 变动 | 弱 | 强 |
| 已实测跑通 | ✅ 2026-12-10 | ✅ 多次跑通 |

**结论**：官方 API 更"正规"、更适合服务器/自动化场景；
浏览器路线门槛低、更抗环境变动。**日常用浏览器路线，需要无人值守/服务器化时用官方 API。**

## 八、出处

- 新增草稿：<https://developers.weixin.qq.com/doc/subscription/api/draftbox/draftmanage/api_draft_add>
- 草稿箱总览（公众号）：<https://developers.weixin.qq.com/doc/subscription/guide/product/draft.html>
- 草稿箱总览（服务号）：<https://developers.weixin.qq.com/doc/service/guide/product/draft.html>
- 接口调用额度说明：<https://developers.weixin.qq.com/doc/subscription/guide/dev/api/limit>
- 接口报警和排查指引：<https://developers.weixin.qq.com/doc/subscription/guide/dev/api/warn_guide.html>
- 素材管理（公众号）：<https://developers.weixin.qq.com/doc/subscription/guide/product/asset.html>

> 旧文档路径（`/doc/offiaccount/...`）已全部 404 并迁移，勿再引用。
