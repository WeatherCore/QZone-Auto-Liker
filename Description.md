# Description

## 中文版

QZone Auto Liker 是一个在 Windows 上自动给 QQ 空间好友动态点赞的脚本：Selenium 驱动无头 Chrome 渲染并点赞，Requests 预检 Cookie，失效自动拉起 Chrome 重登。核心机制：CDP 还原含 domain/secure/httpOnly/expiry/sameSite 的完整 Cookie 补齐无头会话；按 Chrome 主版本自动下载 ChromeDriver 并原子替换；data-unikey 去重 + item-on 判已赞；失败下一轮重试、浏览器异常自动重启；日志轮转不落 Cookie。由 ck.py、main.py 两个 Python 脚本构成，仅依赖 requests、selenium，适合个人自动化学习与小规模自用。

## English

QZone Auto Liker is a small Windows automation that keeps liking your friends' QZone moments. Selenium drives a headless Chrome to render the feed and click the like buttons, while Requests pre-checks the saved cookie and relaunches a visible Chrome for a fresh login when it expires. Built for unattended runs: full cookie attributes (domain, secure, httpOnly, expiry, sameSite) are restored through CDP so the headless session survives, the matching ChromeDriver is fetched by Chrome major version and swapped in atomically, likes are de-duplicated by data-unikey and checked against the item-on state, failed likes retry on the next round, browser errors trigger a restart, and rotating logs carry status, counts and nicknames — never cookies. Two Python files, ck.py (login, driver, config) and main.py (polling, liking), depend only on requests and selenium. Suited to personal automation learning and small-scale self-use.
