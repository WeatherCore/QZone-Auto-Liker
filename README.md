<div align="center">

# 👍 QZone Auto Liker

**一个在 Windows 上自动给 QQ 空间好友动态点赞的脚本 —— 登录状态自己查，失效了自己拉起登录**

*Log in once, like on autopilot.*

Python 3.9+ · Selenium 4 · Requests · Headless Chrome

[![Python](https://img.shields.io/badge/Python-3.9+-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Selenium](https://img.shields.io/badge/Selenium-4.20+-43B02A?style=flat-square&logo=selenium&logoColor=white)](https://www.selenium.dev/)
[![Requests](https://img.shields.io/badge/Requests-2.31+-2E86DE?style=flat-square)](https://requests.readthedocs.io/)
[![Platform](https://img.shields.io/badge/Platform-Windows%2010%20%7C%2011-0078D6?style=flat-square&logo=windows&logoColor=white)](#-快速开始)
[![Chrome](https://img.shields.io/badge/Browser-Google%20Chrome-4285F4?style=flat-square&logo=googlechrome&logoColor=white)](https://www.google.com/chrome/)
[![License](https://img.shields.io/badge/License-MIT-D4AF37?style=flat-square)](./LICENSE)

[快速开始](#-快速开始) · [架构总览](#-架构总览) · [核心机制](#-核心机制) · [项目结构](#-项目结构)

</div>

---

> ### 💭 只做一件事
> 打开 QQ 空间、翻好友动态、逐个点“赞”——这件事不值得占用你的注意力。
> QZone Auto Liker 用**真实的 Chrome 渲染页面**完成整个流程：登录一次，剩下的交给无头浏览器轮询。

---

## 📖 项目简介

QZone Auto Liker 是一个只做一件事的 Windows 小工具：**定时检查 QQ 空间好友动态，把没有点过赞的动态点上赞**。

它不解析静态 HTML，也不构造内部接口参数，所有关键动作都在真实浏览器里完成：`ck.py` 打开有界面 Chrome 让你登录一次并把 Cookie 落盘，`main.py` 之后每次都用无头 Chrome 还原登录态、加载好友动态、点击页面上的点赞按钮。登录态失效时，`main.py` 会再次拉起 `ck.py` 重新登录，然后继续轮询。

整个项目只有 **两个 Python 文件、两个第三方依赖**（`requests`、`selenium`，见 [requirements.txt](./requirements.txt)）。适合作为 **Selenium 页面自动化 / 登录态维护** 的参考实现，也可以直接当个人小工具使用。

## ✨ 功能全景

- 🔐 **登录态预检** — 启动时先用 Requests 携带已保存的 Cookie 访问动态页并跟随跳转，返回 200 且最终 URL 不在登录页、仍属于 `user.qzone.qq.com` 才认为有效（`main.py` `cookie_is_valid`）
- 🧭 **自动登录** — Cookie 无效 / 不存在 / 与 `--qq` 不一致时，以子进程方式运行 `ck.py`，拉起有界面 Chrome 完成登录（`main.py` `ensure_login`）
- 🧩 **ChromeDriver 自动匹配** — 扫描本机 Chrome 安装目录取主版本，从 Chrome for Testing 下载对应的 `win32` / `win64` 驱动，先写 `.tmp` 再原子替换为 `chromedriver.exe`（`ck.py` `get_chrome_version` / `download_driver`）
- 🍪 **完整 Cookie 还原** — 登录后保存完整 Cookie 列表（`domain`、`path`、`secure`、`httpOnly`、`expiry`、`sameSite`）与 UA，运行时优先用 CDP `Network.setCookie` 注入无头浏览器；配置里没有 `cookies` 列表时，才解析 `cookie_str` 并用 `add_cookie` 回退（`main.py` `inject_cookies`）
- 🖱️ **渲染后点赞** — 等待 `li.f-single` 动态列表渲染完成，找到 `a.qz_like_btn_v3`，用 JS 点击并等待按钮 class 出现 `item-on`（`main.py` `check_feed`）
- 🧮 **每轮最新 10 条** — 不足 10 条时向下滚动加载，最多 5 次；早于这一范围的动态不会被回头处理（`main.py` `load_feed_items`）
- 🎯 **去重与重试** — 以按钮的 `data-unikey` 标识同一条动态，已赞或本轮已尝试的按钮跳过；本轮失败的动态不写任何持久化黑名单，下一轮会再次尝试
- 🩹 **运行期自愈** — 页面回到登录页 → 关闭浏览器 → 重新登录；浏览器异常 → 关闭并重启（`--once` 模式除外）
- ⏱️ **可调轮询** — `--interval` 默认 30 秒，小于 5 秒会被拒绝；`--once` 只检查一轮
- 🧾 **脱敏与轮转日志** — `app.log` 按 1 MB × 3 份轮转，只记录运行状态、动态计数与昵称，不写入 Cookie

## 🏗️ 架构总览

```mermaid
flowchart TB
    U["👤 python main.py --qq QQ号 [--interval] [--once]"]

    subgraph APP["🐍 本地程序"]
        M["main.py<br/>登录态预检 · 无头 Chrome 点赞 · 轮询自愈"]
        K["ck.py（子进程）<br/>有界面 Chrome 登录 · 驱动匹配 · 保存配置"]
    end

    subgraph EXT["🌐 外部服务"]
        QZ["QQ 空间<br/>qzone.qq.com · user.qzone.qq.com"]
        CFT["Chrome for Testing<br/>ChromeDriver 下载清单"]
    end

    subgraph LOCAL["💾 本地文件"]
        CFG[("config.json<br/>qq · cookie_str · cookies · user_agent")]
        DRV(["chromedriver.exe"])
        LOG[("app.log<br/>1MB × 3 轮转")]
    end

    U --> M
    M -->|"Cookie 失效 / 无配置"| K
    M -->|"Requests 预检 / 无头 Chrome 渲染并点击"| QZ
    K -->|"有界面 Chrome 登录"| QZ
    K -->|"原子写 Cookie"| CFG
    M -->|"读取登录态"| CFG
    M -->|"启动 Selenium"| DRV
    K -->|"缺驱动时自动下载"| CFT
    CFT -->|"解压替换"| DRV
    M -->|"运行日志"| LOG
```

**一句话数据流**：`main.py` 预检登录态 → 必要时子进程唤起 `ck.py` 登录 → 无头 Chrome 注入 Cookie → 打开动态页 → 滚动凑够 10 条 → 逐个点击未赞按钮 → 写日志 → `sleep(interval)` 后重复。

## 🔁 一次登录与点赞流程

```mermaid
sequenceDiagram
    autonumber
    participant U as 用户
    participant M as main.py
    participant R as requests
    participant K as ck.py / Chrome
    participant B as 无头 Chrome
    participant Q as QQ 空间

    U->>M: python main.py --qq 123456789
    M->>R: GET user.qzone.qq.com/{qq}/infocenter（带 Cookie）
    R->>Q: 跟随跳转
    Q-->>R: 最终 URL + 状态码
    alt Cookie 有效
        R-->>M: 200 且不在登录页
    else Cookie 无效 / 无配置
        M->>K: subprocess --qq ... --config ...
        K->>Q: 打开 qzone.qq.com 并登录
        Note over K: 非 --manual 时先点已保存头像，否则等待扫码/密码
        Q-->>K: 登录完成
        K->>K: save_config() 原子写 config.json
        K-->>M: 退出码 0
        M->>M: 重新 load_config()
    end
    M->>B: 启动无头 Chrome 并注入 Cookie
    B->>Q: 打开动态页 infocenter?via=toolbar
    loop 每 --interval 秒（默认 30，最小 5）
        M->>B: 等待 li.f-single 渲染
        B->>Q: 滚动 / 读取动态列表
        M->>B: JS 点击未赞的 a.qz_like_btn_v3
        B-->>Q: 提交点赞请求
        Q-->>B: 按钮 class 变为 item-on
        M->>M: 记录 本轮检查/点赞/失败 → app.log
    end
```

## 🎯 设计与取舍

| 问题 | 做法 | 依据 / 落点 |
| --- | --- | --- |
| 怎么判断 Cookie 还能不能用 | 用 Requests 发一次 GET 并跟随跳转，不启动浏览器 | `main.py` `cookie_is_valid()`：查到 200、最终 URL 非登录页且仍属于 `user.qzone.qq.com` |
| 登录态怎么带进无头浏览器 | 优先还原带完整属性的 `cookies`（CDP）；没有该列表时才退回 `cookie_str` + `add_cookie` | `main.py` `inject_cookies()`；`ck.py` `save_config()` 同时写两份 |
| 点赞动作怎么做 | 不解析静态 HTML、不构造内部接口参数，直接在渲染后的 DOM 上点击 | 2.0.4 起改为读取浏览器渲染后的动态并调用页面点赞按钮；2.0.5 起配置不再需要 `g_tk` |
| 登录要用户做什么 | 只尝试点击本机已保存的**指定 QQ** 头像；找不到就交给用户扫码/密码 | `ck.py` `click_saved_account()` 只匹配 `img_out_{qq}`；脚本不保存密码 |
| 检查多少动态 | 每轮只取最新 10 条，不足时最多滚动 5 次 | `main.py` `FEED_LIMIT = 10`、`MAX_SCROLLS = 5`，旧动态不回溯 |

## 🧰 技术栈

| 分类 | 选型 | 用途 |
| --- | --- | --- |
| 语言 | Python 3.9+ | 两个脚本，无第三方框架 |
| 浏览器自动化 | Selenium 4.20+ | 有界面 Chrome 登录、无头 Chrome 点赞、CDP Cookie 注入 |
| HTTP 客户端 | Requests 2.31+ | 登录状态预检（GET 动态页）、下载 ChromeDriver |
| 浏览器 | Google Chrome | 登录窗口（有界面）+ `--headless=new` 点赞浏览器 |
| 驱动 | ChromeDriver | 缺失时按本机 Chrome 主版本自动下载；也可用 `--driver` 指定 |
| 日志 | 标准库 `logging` + `RotatingFileHandler` | `app.log`（1MB × 3）+ 控制台输出 |
| 平台 | Windows 10 / 11 | 通过 `PROGRAMFILES` / `PROGRAMFILES(X86)` / `LOCALAPPDATA` 探测 Chrome，驱动为 `.exe` |

## 📁 项目结构

```
Auto-Liking-QQzone/
├── main.py              # 👍 主程序：轮询调度、登录预检、无头浏览器点赞、异常自愈
├── ck.py                # 🔐 登录脚本：Chrome 登录、驱动自动匹配、Cookie 原子保存
├── requirements.txt     # 📦 requests>=2.31,<3 · selenium>=4.20,<5
├── config.json          # 🔑 登录凭据（首次登录生成，含 Cookie，勿提交）
├── chromedriver.exe     # 🚗 ChromeDriver（缺失时自动下载，勿提交）
├── app.log              # 🧾 运行日志（1MB × 3 轮转，已被 .gitignore 忽略）
├── CHANGELOG.md         # 📝 版本变更记录
├── Description.md       # 🪪 项目名片：中英双版简介（GitHub About / 搜索摘要用）
├── LICENSE              # ⚖️ MIT License
└── .gitignore           # 🙈 通用 Python 忽略规则
```

<details>
<summary><b>🧭 文件级函数地图</b>（点击展开）</summary>

**main.py — 主程序**

| 函数 | 职责 |
| --- | --- |
| `setup_logging()` | 配置 `app.log` 轮转日志（1MB × 3）与控制台输出；在 `parse_args()` 之后调用，`--help` 不会建日志 |
| `validate_qq()` / `resolve_qq()` | QQ 号格式校验（5–12 位数字、不以 0 开头）；来源优先级 `--qq` → `config.json` → 终端输入 |
| `load_config()` | 读取并校验 `qq` / `cookie_str` / `user_agent` 必填字段 |
| `request_headers()` / `cookie_is_valid()` | 组装 `User-Agent` + `Cookie` 请求头；用 Requests 请求动态页，确认 200 且最终 URL 不在登录页 |
| `open_login()` / `ensure_login()` | 以当前解释器子进程运行 `ck.py`；Cookie 有效则直接复用配置 |
| `inject_cookies()` | 优先 CDP `Network.setCookie` 注入完整 Cookie，否则解析 `cookie_str` 回退 `add_cookie` |
| `start_browser()` / `close_driver()` | 启动无头 Chrome（`--headless=new`）并注入 Cookie；安全退出 |
| `is_login_page()` | 页面级登录判断：当前 URL 或 `iframe#login_frame` 的 `src` 含 `ptlogin` |
| `get_nickname()` / `button_is_liked()` | 取昵称：先找 `.f-single-head a.f-name`，回退到 `a.nickname`；判断已赞：class 是否含 `item-on` |
| `load_feed_items()` | 不足 `limit` 条时向下滚动，最多 `MAX_SCROLLS` 次，每次最多等 `SCROLL_WAIT` 秒 |
| `check_feed()` | 单轮点赞：等待渲染 → 找未赞按钮 → JS 点击 → 等待 `item-on` → 计数 |
| `interval_value()` / `parse_args()` / `main()` | 轮询间隔下限 5 秒；CLI 解析；轮询主循环与异常自愈（`LoginRequired` 类在 `main.py` 中定义） |

**ck.py — 登录脚本**

| 函数 | 职责 |
| --- | --- |
| `validate_qq()` / `resolve_qq()` | 同上；`--qq` 缺失时读取 `config.json`，再不行才提示终端输入 |
| `is_login_url()` | 判断 URL 是否属于登录流程（`login` / `ptlogin` / `passport` 关键字，`i.qq.com` 主机） |
| `get_chrome_version()` | 扫描本机 Chrome 安装目录，取四段式版本号最大的目录 |
| `download_driver()` | 从 Chrome for Testing 清单下载主版本匹配的 `chromedriver.exe`，先写 `.tmp` 再原子替换 |
| `create_driver()` | 创建 Chrome；`headless=True` 时加 `--headless=new`，缺驱动时自动下载 |
| `click_saved_account()` | 切入 `login_frame`，寻找并点击 `img_out_{qq}` 已保存头像，最长 10 秒 |
| `wait_for_login()` | 轮询等待进入 `user.qzone.qq.com` 且不在登录页，最长 180 秒 |
| `save_config()` | 要求存在 `p_skey` / `skey`，保存 `qq` / `cookie_str` / `cookies` / `user_agent` / `updated_at` |
| `login()` / `parse_args()` / `main()` | 登录编排；`--qq` / `--config` / `--manual` / `--driver`；退出码 0 成功、1 登录失败、2 QQ 号无效 |

</details>

## 🚀 快速开始

### 0️⃣ 环境要求

| 组件 | 要求 | 说明 |
| --- | --- | --- |
| 操作系统 | Windows 10 / 11 | 项目按 Windows 路径与 `chromedriver.exe` 编写 |
| Python | 3.9 或更高 | 用 `python --version` 确认 |
| Google Chrome | 已安装 | 登录时有界面打开，点赞时以 `--headless=new` 运行 |
| 网络 | 能访问 `qzone.qq.com`、`googlechromelabs.github.io`、`storage.googleapis.com` | 后两者用于查询并下载 ChromeDriver（也可手动指定 `--driver`） |
| ChromeDriver | 可选 | 默认自动下载；也可用 `--driver` 指定本地文件 |

### 1️⃣ 安装依赖

在项目目录打开 PowerShell 或命令提示符：

```powershell
# 建议使用虚拟环境（可选）
python -m venv .venv
.\.venv\Scripts\Activate.ps1     # cmd 下用 .venv\Scripts\activate

python -m pip install -r requirements.txt
```

### 2️⃣ 首次运行：登录并开始

```powershell
python main.py --qq 123456789
```

把 `123456789` 换成你的 QQ 号。第一次运行会：

1. 检查 `config.json`，没有有效登录信息就启动**有界面 Chrome** 打开 `qzone.qq.com`；
2. 若浏览器里已保存该 QQ 的头像，自动点击登录（最多等 10 秒）；否则请在 **3 分钟**内扫码或输入密码；
3. 登录成功后把 Cookie 写入 `config.json`，随后启动**无头 Chrome** 开始检查最新的 10 条动态。

> 登录失败时先看控制台输出，也可以直接运行 `python ck.py --qq 123456789` 单独完成登录。

### 3️⃣ 日常使用

```powershell
python main.py                  # 默认每 30 秒检查一次
python main.py --interval 60    # 改为每 60 秒（不能小于 5）
python main.py --once           # 只检查一轮后退出
python main.py --manual-login   # 需要登录时，等你在浏览器里手动操作
```

### 4️⃣ 只想重新登录

```powershell
python ck.py --qq 123456789 --manual   # 手动扫码/密码登录并更新 config.json
python ck.py                            # 使用 config.json 里的 QQ 号重新登录
```

### 5️⃣ 使用本地 ChromeDriver

自动下载失败（网络受限、Chrome 版本特殊）时，从 [Chrome for Testing](https://googlechromelabs.github.io/chrome-for-testing/) 下载与浏览器主版本一致的驱动，然后：

```powershell
python main.py --driver C:\tools\chromedriver.exe
python ck.py --qq 123456789 --manual --driver C:\tools\chromedriver.exe
```

### 6️⃣ 确认在工作

打开 `app.log` 或看控制台，每一轮结束会有一行摘要：

```text
2026-12-20 11:42:06,052 [INFO] 本轮检查 10 条动态，点赞 2 条，失败 0 条
```

- `本轮检查 N 条`：本轮读取到的最新动态条数（最多 10 条）；
- `点赞 X 条`：本轮成功点上赞的数量，日志里还会出现 `点赞成功: <昵称>`；
- `失败 Y 条`：点击后没有等到已赞状态的数量，会在下一轮重试（`--once` 下没有下一轮）。

## ⚙️ 配置与参数

### `config.json`

默认路径为脚本同目录下的 `config.json`（可用 `--config` 指定）。它由 `ck.py` 登录成功后生成，**含登录 Cookie，请勿提交到 Git 或发给他人**。

| 字段 | 是否必填 | 写入者 | 说明 |
| --- | :---: | --- | --- |
| `qq` | ✅ | `ck.py` | 5–12 位数字且不以 0 开头；一个配置文件只对应一个 QQ |
| `cookie_str` | ✅ | `ck.py` | `name=value; name2=value2` 拼接串，用于 Requests 预检和 `add_cookie` 回退 |
| `cookies` | 自动写入 | `ck.py` | 完整 Cookie 数组（`name` / `value` / `domain` / `path` / `secure` / `httpOnly` / `expiry` / `sameSite`），优先走 CDP 注入 |
| `user_agent` | ✅ | `ck.py` | 登录浏览器的 `navigator.userAgent`，Requests 请求头使用 |
| `updated_at` | 自动写入 | `ck.py` | 最近一次保存时间（`YYYY-MM-DD HH:MM:SS`） |

配置先写 `config.json.tmp` 再原子替换，登录中断不会留下半截 JSON。旧的 `g_tk` 字段自 2.0.5 起不再需要。

> 💡 最小可用配置就是登录后自动生成的完整文件，**通常不需要手改**；脚本不保存 QQ 密码，但会把登录态（Cookie）留在本地，请只使用自己的账号。

<details>
<summary><b>⌨️ 命令行参数一览</b>（点击展开）</summary>

**main.py**

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `--qq` | 读取 `config.json`；读取失败时在交互式终端提示 | 指定 QQ 号；首次运行需要 |
| `--config` | 脚本同目录的 `config.json` | 配置文件路径 |
| `--interval` | `30` | 轮询间隔（秒），小于 5 会被拒绝 |
| `--manual-login` | 关闭 | 触发登录时等待手动操作（传给 `ck.py --manual`） |
| `--driver` | 脚本同目录的 `chromedriver.exe`（不存在则自动下载） | 本地 ChromeDriver 路径 |
| `--once` | 关闭 | 只检查一次后退出 |

**ck.py**

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `--qq` | 读取 `config.json`；读取失败时在交互式终端提示 | QQ 号 |
| `--config` | 脚本同目录的 `config.json` | 配置文件路径 |
| `--manual` | 关闭 | 不尝试点击已保存账号，等待手动登录 |
| `--driver` | 自动下载 | 本地 ChromeDriver 路径 |

退出码：`main.py` 正常结束 0，配置 / 登录 / 浏览器错误 1（`--once` 模式下的 `WebDriverException` 例外：记录警告并返回 0）；`ck.py` 成功 0、登录失败 1、QQ 号无效 2。

</details>

<details>
<summary><b>⏱️ 固定阈值（源码常量）</b>（点击展开）</summary>

| 常量 | 值 | 位置 | 作用 |
| --- | --- | --- | --- |
| `FEED_LIMIT` | 10 | `main.py` | 每轮最多检查的最新动态条数 |
| `MAX_SCROLLS` | 5 | `main.py` | 动态不足时的最大滚动次数 |
| `SCROLL_WAIT` | 3 秒 | `main.py` | 每次滚动后等待新动态出现的上限（每 0.25 秒轮询一次） |
| `LOGIN_WAIT` | 15 秒 | `main.py` | 等待 `li.f-single` 渲染的上限 |
| `LIKE_WAIT` | 5 秒 | `main.py` | 点击后等待 `item-on` 的上限 |
| `REQUEST_TIMEOUT` | 15 秒 | `main.py` | 登录状态预检请求超时 |
| `LOG_MAX_BYTES` / `LOG_BACKUP_COUNT` | 1,000,000 / 3 | `main.py` | `app.log` 轮转大小与保留份数 |
| 连续点赞间隔 | 1 秒 | `main.py` `check_feed()` | 每次点击后固定等待 |
| `--interval` 下限 | 5 秒 | `main.py` `interval_value()` | 小于 5 秒直接报参数错误 |
| `SAVED_ACCOUNT_TIMEOUT` | 10 秒 | `ck.py` | 等待已保存账号头像出现 |
| `LOGIN_TIMEOUT` | 180 秒 | `ck.py` | 等待用户完成登录 |

这些阈值没有做成 CLI 参数；需要调整时修改对应常量后重启脚本。

</details>

## 🔬 核心机制

### 🔐 登录态生命周期

1. **预检** — `ensure_login()` 先读配置；只有当配置里的 `qq` 与本次 `--qq` 相同时，才用 `cookie_is_valid()` 发 GET `https://user.qzone.qq.com/{qq}/infocenter`（15 秒超时）并跟随跳转。返回 200、最终 URL 不是登录页（`login` / `ptlogin` / `passport` 关键字或 `i.qq.com` 主机）且仍属于 `user.qzone.qq.com`，才判定有效。
2. **换新** — 无效时 `open_login()` 用 `sys.executable` 起子进程运行 `ck.py --qq ... --config ...`；登录成功后 `config.json` 被原子更新，主进程重新加载。
3. **运行期兜底** — `check_feed()` 发现页面是登录页（当前 URL 或 `iframe#login_frame` 的 `src` 含 `ptlogin`）就抛出 `LoginRequired`；主循环关闭浏览器、重新登录并重启。其他 `WebDriverException` 触发重启（`--once` 除外）。

### 🍪 为什么存两份 Cookie

- `cookies`：Selenium `driver.get_cookies()` 的完整结构，带 `domain`、`secure`、`httpOnly`、`expiry`、`sameSite`。`inject_cookies()` 用 CDP `Network.setCookie` 逐条还原，并把 `expiry` 映射为 CDP 的 `expires`。
- `cookie_str`：`name=value; ...` 拼接串。Requests 预检直接放进 `Cookie` 请求头；当配置里没有完整 `cookies` 列表时，Selenium 用 `driver.add_cookie`（domain 固定 `.qq.com`）逐条回退注入。

> 只有 `p_skey` 或 `skey` 存在时，`save_config()` 才认为登录成功并落盘。

### 🧩 ChromeDriver 自动匹配

- `get_chrome_version()` 扫描 `%PROGRAMFILES%`、`%PROGRAMFILES(X86)%`、`%LOCALAPPDATA%` 下的 `Google/Chrome/Application`，取四段版本号最大的目录。
- `download_driver()` 取主版本号，从 Chrome for Testing 的 `latest-versions-per-milestone-with-downloads.json` 找对应 `chromedriver` 下载项；`PROCESSOR_ARCHITECTURE` 以 `64` 结尾选 `win64`，否则 `win32`。
- 下载的 zip 中解出 `chromedriver.exe`，先写 `chromedriver.tmp` 再 `replace()` 成 `chromedriver.exe`；失败会清理临时文件。`--driver` 指定了本地文件时不会走自动下载。

### 🖱️ 点赞的判定与节流

- 动态列表选择器为 `li.f-single`，点赞按钮为 `a.qz_like_btn_v3`，已赞状态由按钮 class 中是否包含 `item-on` 判定。
- 每一轮用 `attempted` 集合记录本轮已点击按钮的 `data-unikey`，避免同一条动态反复点击；元素过期（`StaleElementReferenceException`）时 `button_is_liked()` 直接按已赞处理。
- 点击用 `driver.execute_script("arguments[0].click()", button)`，随后最多等 `LIKE_WAIT = 5` 秒看按钮是否变为已赞；每次点击后固定 `sleep(1)`。
- 失败只计数并告警，不落任何持久化记录，因此**下一轮会重试**。

### 🧾 日志与凭据

- `app.log` 使用 `RotatingFileHandler`（1,000,000 字节 × 3 份），同时输出到控制台。
- 日志以运行状态为主（检查条数、点赞/失败数、昵称与异常摘要），不记录 Cookie 或 User-Agent。
- 登录凭据只存在本地 `config.json`；如需手动编辑，保持 `qq`、`cookie_str`、`user_agent` 三个必填字段。

## ⚠️ 注意事项与已知限制

- **仅 Windows**：Chrome 版本探测只查 Windows 安装目录，驱动下载只取 `win32` / `win64` 的 `chromedriver.exe`。
- **页面结构与选择器耦合**：`li.f-single`、`a.qz_like_btn_v3`、`data-unikey`、`item-on`、`iframe#login_frame`、`.f-single-head a.f-name` / `a.nickname` 以及登录 URL 关键字都写死在代码里；QQ 空间改版后需要同步更新。
- **只处理最新 10 条**：不足 10 条时最多滚动 5 次；更早的动态不会因后续轮询被翻出来处理。
- **`--once` 没有下一轮**：单次模式下点赞失败不会重试，浏览器异常也不会自动重启（仅记录警告并以 0 退出）。
- **登录窗口不是无头的**：首次登录 / Cookie 失效时需要本机桌面环境完成登录；点赞阶段的 Chrome 才是 `--headless=new`。
- **启动即运作**：第一次运行 `python main.py --qq ...` 在登录成功后就会立刻检查并点赞；如果只想先登录、稍后再跑，请先执行 `python ck.py --qq ...`。
- **敏感文件**：`config.json` 含 Cookie，`chromedriver.exe` 为运行时下载的本机驱动；两者当前未被 `.gitignore` 排除，提交前请确认不要带进版本库（`app.log` 已由 `*.log` 忽略）。
- **账号与合规**：自动化操作可能触发平台风控或限制，请控制频率；本项目仅供学习和个人测试，使用者自行遵守相关服务条款。

## 📝 版本记录

当前版本 **2.0.5**（2026-12-20）：每轮只检查最新 10 条并支持滚动加载、失败动态下一轮重试、修复登录状态识别（`i.qq.com` / 登录框）、只点击指定 QQ 的已保存账号、浏览器异常自动重启、完整 Cookie 保存与还原、`--help` 不再创建日志且日志轮转。

完整变更见 [CHANGELOG.md](./CHANGELOG.md)。

---

<div align="center">

## 🤝 参与贡献

**Fork → Branch → PR**，欢迎提交 issue 或改进页面选择器适配。

📜 本项目基于 [MIT License](./LICENSE) 开源

**如果这个脚本帮你省下了点时间，欢迎点个 Star ⭐**

</div>
