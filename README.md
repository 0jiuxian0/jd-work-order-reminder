# 京东开放平台工单回复提醒

监控京东开放平台「处理中」工单，当京东客服有新回复时弹出 Windows 桌面通知、播放提示音，并自动打开工单详情页。

## 使用说明

**解压 zip 后，双击 `启动.bat` 即可运行。** 无需命令行，无需改 `jd_pin`（登录后自动读取）。

首次运行会弹出浏览器，在京东开放平台完成登录即可；之后工具会在后台轮询，有新回复时桌面通知 + 提示音 + 自动打开工单详情。

### 便携版 vs 源码版：双击 `启动.bat` 的区别

两个版本**入口相同**（都是双击 `启动.bat`），差别在于 zip 里是否已带好运行环境：

| | 便携版 | 源码版 |
|---|---|---|
| zip 体积 | ~230MB | ~1MB |
| 解压后双击 `启动.bat` | **直接启动**，几秒内出浏览器 | **首次**需联网安装运行环境（约 1–3 分钟），装完后与便携版一样 |
| 是否写入全局环境 | 否，Python 和浏览器都在项目目录 | 否，安装到项目内 `runtime/python/`、`browsers/` |
| 安装位置 | 解压即含 `runtime/`、`browsers/` | 首次启动时自动下载到**当前解压目录** |
| 适合谁 | 不想等安装、无 Python 的同事 | 能接受首次等待、或带宽/存储更省 |

**便携版 `启动.bat` 流程：**

```
双击 启动.bat → 用项目内 runtime/python 启动 → 弹出浏览器登录
```

**源码版 `启动.bat` 流程：**

```
双击 启动.bat
  ├─ 首次：检测/安装 runtime/python + browsers（项目目录内，不污染全局）
  │         （若 PATH 只有 Windows 假 python，会自动用 PowerShell 下载）
  └─ 之后：与便携版相同，直接启动
```

### 快速开始

**便携版（推荐大多数同事）：**

1. 解压 `jd-work-order-reminder-portable.zip`
2. 双击 **`启动.bat`**
3. 浏览器登录京东即可

**源码版（体积小）：**

1. 解压 `jd-work-order-reminder-source.zip`
2. 双击 **`启动.bat`**
3. 首次等待安装完成（需联网），再登录京东

> 源码版若 PowerShell 被环境策略禁用，可安装 [Python 3.11+](https://www.python.org/downloads/) 后再双击 `启动.bat`，或改用便携版。

---

## 打包发布（维护者）

执行以下命令一次，生成 **两个 zip**，按需发给同事：

```bat
pack-all.bat
```

| 文件 | 体积 | 适合谁 |
|---|---|---|
| `dist\jd-work-order-reminder-portable.zip` | ~230MB | 不想装环境，解压即用 |
| `dist\jd-work-order-reminder-source.zip` | ~1MB | 体积小，首次启动自动装到项目目录 |

也可以单独打包：

```bat
pack-portable.bat   :: 仅便携版
pack-source.bat     :: 仅源码版
```

**便携版打包为什么慢？** 首次需下载 Chromium（约 180MB）。优化方式：

1. **最快**：先在本机执行过 `setup.bat`（或 `playwright install chromium`），打包时会**直接复用** `%LOCALAPPDATA%\ms-playwright` 里已有浏览器，通常几秒完成。
2. **国内下载**：无缓存、必须下载时，默认走 [npmmirror 镜像](https://npmmirror.com/)，比官方 `cdn.playwright.dev` 快很多（约 1 分钟内）。
3. **二次打包**：结果缓存在 `build/cache/`，**不加 `--force` 时会直接用缓存**，通常也是几秒。

> **`--download` 和 `--force` 是两回事：**
> - `--download mirror|cdn`：只决定**需要下载时**走镜像还是官方 CDN，**不会**跳过缓存。
> - `--force`：清空 `build/cache/` 并强制重新构建；要测下载速度或换下载源，**必须加 `--force`**。

日常打包（有缓存就用缓存，没有才下载）：

```bat
pack-portable.bat
```

强制重新下载浏览器，走国内镜像（测镜像速度用这个）：

```bat
.venv\Scripts\python.exe scripts\build_portable.py --force --download mirror
```

强制重新下载浏览器，走官方 CDN（国内通常很慢，不推荐）：

```bat
.venv\Scripts\python.exe scripts\build_portable.py --force --download cdn
```

---

## 本机开发（可选）

仍可用传统 venv 方式：

```bat
setup.bat
run.bat
```

## 配置（可选）

[`config.yaml`](config.yaml) 均有默认值，一般不用改。

| 配置项 | 说明 |
|---|---|
| `jd_pin` | 留空即可，登录后自动读取 |
| `poll_interval_seconds` | 轮询间隔（秒），默认 60 |
| `browser.headless` | 建议 `false`，保持可见窗口 |

## 日志

- 控制台：轮询进度、工单表格
- 详细日志：`storage/app.log`

## 清除登录态

```bat
reset-login.bat
启动.bat
```

或：

```bat
del /q storage\browser_state.json
rd /s /q storage
```

## 常见问题

| 现象 | 处理 |
|---|---|
| 登录过期 | `reset-login.bat` 后重新启动 |
| 便携版双击闪退 | 命令行运行 `启动.bat` 查看报错 |
| 源码版首次启动失败 | 删除 `runtime/`、`browsers/`、`build/` 后重试；或改用便携版 |

## 安全说明

- `storage/` 含登录态，勿分享
- 分发 zip 不要带 `storage/`
