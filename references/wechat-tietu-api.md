# 微信公众号「贴图文章」内部 API 原理与踩坑

> 本文记录的是**实测结论**，不是猜的。每条铁律都对应一次真实的失败。
> 适配脚本：`scripts/mp_publish.py`、`scripts/mp_verify.py`、`scripts/mp_cdp.py`。

## 1. 这是第三条路线

既不是官方 API，也不是模拟鼠标点击，而是「让已登录的浏览器替我调它自己的接口」：

```
Python 脚本
   ↓ CDP（WebSocket，默认端口 9444）连接已登录 Chrome
   ↓ Runtime.evaluate —— 在页面上下文里执行 JS
页面内部（带真实 cookie / token / 同源）
   ↓ 调微信后台自己的内部接口
POST /cgi-bin/operate_appmsg?t=ajax-response&sub=create&type=77&token=...
   ↓
草稿箱里出现 type=77 的贴图文章
```

三个要点：

1. **驱动方式** —— CDP `Runtime.evaluate`。JS 在页面上下文里跑，cookie、token、referer、CSRF 校验天然满足。
2. **接口** —— 微信后台网页自己的内部接口 `cgi-bin/operate_appmsg?sub=create&type=77`。
   `type=77` + `createType=8` = 贴图文章。**不需要 AppID / AppSecret。**
3. **存稿入口** —— 点「保存为草稿」按钮（用 JS `.click()`，不是鼠标坐标）。
   草稿保存和「发表」是同一个接口的不同参数，所以两条路都走得通。

### 路线对比

| 路线 | 可行性 | 说明 |
|---|---|---|
| 官方 API `draft/add` + `freepublish/submit` | 需密钥 | 要 AppID + AppSecret，且订阅号个人常无草稿 API 权限 |
| CDP 模拟鼠标点击 | ❌ **实测无效** | 见铁律 1 |
| **CDP + 页面内调内部接口** | ✅ **本方案采用** | 零密钥，一次跑通 |

## 2. 环境前提

- 有头 Chrome，开着 **CDP 端口 9444**（端口不同就设环境变量 `MP_CDP_PORT`）。
- 已扫码登录公众号后台。**token 会变**，所有脚本都从当前页面 URL 运行时解析，不硬编码。
- 贴图编辑器入口（**贴图，不是普通图文**）：

  ```
  https://mp.weixin.qq.com/cgi-bin/appmsg?t=media/appmsg_edit_v2&action=edit&isNew=1&type=77&createType=8&token=<TOKEN>&lang=zh_CN
  ```

## 3. 铁律（都是踩过的坑，别重蹈）

1. **CDP 鼠标事件（`Input.dispatchMouseEvent`）对微信后台完全无效** —— 连素材库对话框的「取消」和编辑器里的「保存为草稿」都点不动。**一律用 JS `.click()` 或直接调内部方法。**
   （`mp_click.py` / `mp_type.py` 仅保留作诊断，docstring 已标注无效。）
2. **ProseMirror 标题/描述框不是 input**，是 `contenteditable`。
   → `el.focus()` + `document.execCommand("insertText", false, txt)` + `dispatchEvent(new Event("input"))`。
   标题是 `.ProseMirror` 第 1 个，描述是第 2 个；隐藏 textarea 是 `.js_title`。
   描述框自带 placeholder widget，读文本时第 2 个 `.ProseMirror` 才是真描述。
3. **上传 scene 必须对**。贴图编辑器组件的 webuploader 用 `uploadQuery={scene:5,...}`；
   直传走 `scene=8` 会「后端存了但组件不认」—— 图进了素材库，编辑器列表不渲染。
   → **必须走素材库对话框里的上传入口**（class 含 `global-media` 的 input）。
4. **素材库对话框里缩略图是 `<i class="weui-desktop-img-picker__img-thumb">`（background-image）**，
   不是 `<img>`；选择框是 `span.image_dialog__checkbox`。
   但**点它也没用**（铁律 1），所以不走勾选，走「内部 API 注入」。
5. **素材库按上传时间倒序排**。想要 1→7 顺序，注入时自己按序构造（`--order` 参数）。
6. **file_id 从素材库页的服务端渲染 HTML 里正则提取**：

   ```regex
   /\{"file_id":(\d+),"name":"([^"]*)".*?"cdn_url":"([^"]+)"/g
   ```

7. **草稿箱接口查不到新草稿** —— `cgi-bin/appmsg?action=list` 返回的是「历史图文素材」。
   核验一律用 appmsgid 直达：

   ```
   cgi-bin/appmsg?t=media/appmsg_edit&action=edit&appmsgid=<ID>&type=77&token=...
   ```

8. **PowerShell 传 JS/引号会坏** → 写 `.js` 文件再传路径；或用 `mp_api_probe.py` 传文件。
9. **标题 ≤20 字、描述 ≤1000 字**，超了微信会拒。脚本已内置校验并报错拦住。

## 4. 内部 API 注入细节

贴图编辑器是个 Vue 组件 `.image-selector`，可以拿到它的实例：

```js
const vm = document.querySelector('.image-selector').__vue__;
vm.innerList = [];
await vm.formatList(items.map(x => ({
  file_id: x.file_id, url: x.cdn_url, loading: true, width: 1120, height: 1504
})));
vm.onChange();
```

- `innerList` 每项：`{file_id, cdn_url, url, loading, width, height, seq}`。
- `formatList` 会请求 `/cgi-bin/filepage?action=getimgext&fileid=<id>` 拿真实宽高。
- `url` 必须填 `cdn_url`，与 `uploadComplete` 内部行为一致。
- `onChange()` 把数据同步给父组件，**首图自动成为封面**。
- `getImgFromLib()` 是「打开素材库选择」的入口，本方案用它来打开对话框完成上传。
- `uploadQuery` = `{scene:5, writetype:"doublewrite", groupid:1}`。

## 5. 核验口径

`mp_verify.py` 打开草稿后固定查四项，**全过才算成功**：

| 检查项 | 判定 |
|---|---|
| 标题非空 | 标题文本长度 > 0 |
| 描述非空 | 描述文本长度 > 0 |
| 图片数 = 期望 | `innerList` 长度 == 传入张数 |
| 文章类型 type=77 | 草稿 URL / 页面状态确认是贴图文章 |

四项任一不过，就按上面的铁律排查，不要盲目重试。

## 6. 合规与安全

- **默认只保存草稿，不群发**。要发表必须用户明确要求，再加 `--publish`。
- 贴图文章配图建议 **1120×1504**（3:4 竖版），首图自动作封面。
- **不删除素材库里的任何东西**（包括重复的「粘贴图片_xxx」残留），要清理由用户逐条指名。
- 存稿前把标题、描述、配图顺序给用户过目。
