# -*- coding: utf-8 -*-
"""QQ 空间好友动态自动点赞。"""

import argparse
import json
import logging
import subprocess
import sys
import time
from logging.handlers import RotatingFileHandler
from pathlib import Path

import requests
from selenium.common.exceptions import (
    StaleElementReferenceException,
    TimeoutException,
    WebDriverException,
)
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

from ck import create_driver, is_login_url


BASE_DIR = Path(__file__).resolve().parent
DEFAULT_CONFIG = BASE_DIR / "config.json"
LOGIN_SCRIPT = BASE_DIR / "ck.py"
REQUEST_TIMEOUT = 15
FEED_LIMIT = 10
MAX_SCROLLS = 5
SCROLL_WAIT = 3
LOGIN_WAIT = 15
LIKE_WAIT = 5
LOG_MAX_BYTES = 1_000_000
LOG_BACKUP_COUNT = 3

SCROLL_SCRIPT = (
    "var items = document.querySelectorAll('li.f-single');"
    "if (items.length) { items[items.length - 1].scrollIntoView({block: 'end'}); }"
    "window.scrollTo(0, document.documentElement.scrollHeight);"
)

logger = logging.getLogger(__name__)


class LoginRequired(Exception):
    pass


def setup_logging():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            RotatingFileHandler(
                BASE_DIR / "app.log",
                maxBytes=LOG_MAX_BYTES,
                backupCount=LOG_BACKUP_COUNT,
                encoding="utf-8",
            ),
            logging.StreamHandler(),
        ],
    )


def validate_qq(value):
    qq = str(value or "").strip()
    if not qq.isdigit() or not 5 <= len(qq) <= 12 or qq.startswith("0"):
        raise ValueError("QQ 号格式不正确")
    return qq


def load_config(path):
    try:
        with path.open("r", encoding="utf-8") as file:
            config = json.load(file)
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"无法读取配置: {exc}") from exc

    required = ("qq", "cookie_str", "user_agent")
    if not isinstance(config, dict) or any(
        config.get(key) in (None, "") for key in required
    ):
        raise ValueError("配置内容不完整")
    config["qq"] = validate_qq(config["qq"])
    return config


def resolve_qq(value, config_path):
    if value:
        return validate_qq(value)
    try:
        return load_config(config_path)["qq"]
    except ValueError:
        if sys.stdin.isatty():
            return validate_qq(input("请输入 QQ 号: "))
        raise ValueError("首次运行请使用 --qq 指定 QQ 号")


def request_headers(config):
    return {
        "User-Agent": config["user_agent"],
        "Cookie": config["cookie_str"],
    }


def cookie_is_valid(qq, config):
    url = f"https://user.qzone.qq.com/{qq}/infocenter"
    try:
        response = requests.get(
            url,
            headers=request_headers(config),
            timeout=REQUEST_TIMEOUT,
        )
    except requests.RequestException as exc:
        logger.warning("登录状态检查失败: %s", exc)
        return False
    if response.status_code != 200:
        return False
    final_url = (response.url or "").lower()
    if is_login_url(final_url) or "user.qzone.qq.com" not in final_url:
        return False
    return True


def open_login(qq, config_path, manual, driver_path=None):
    command = [
        sys.executable,
        str(LOGIN_SCRIPT),
        "--qq",
        qq,
        "--config",
        str(config_path),
    ]
    if manual:
        command.append("--manual")
    if driver_path:
        command.extend(["--driver", str(driver_path)])
    return subprocess.run(command, check=False).returncode == 0


def ensure_login(qq, config_path, manual, driver_path=None):
    try:
        config = load_config(config_path)
        if config["qq"] == qq and cookie_is_valid(qq, config):
            return config
    except ValueError:
        pass

    logger.info("需要登录，正在打开 Chrome")
    if not open_login(qq, config_path, manual, driver_path):
        raise LoginRequired("登录没有完成")
    return load_config(config_path)


def inject_cookies(driver, config):
    cookies = config.get("cookies")
    if isinstance(cookies, list) and cookies:
        try:
            driver.execute_cdp_cmd("Network.enable", {})
        except WebDriverException:
            pass
        for cookie in cookies:
            if not isinstance(cookie, dict) or not cookie.get("name"):
                continue
            params = {
                "name": cookie["name"],
                "value": cookie.get("value", ""),
                "domain": cookie.get("domain") or ".qq.com",
                "path": cookie.get("path") or "/",
                "secure": bool(cookie.get("secure")),
                "httpOnly": bool(cookie.get("httpOnly")),
            }
            if cookie.get("expiry") is not None:
                params["expires"] = cookie["expiry"]
            if cookie.get("sameSite"):
                params["sameSite"] = cookie["sameSite"]
            try:
                driver.execute_cdp_cmd("Network.setCookie", params)
            except WebDriverException:
                pass
        return

    for part in str(config.get("cookie_str", "")).split(";"):
        name, separator, value = part.strip().partition("=")
        if not separator:
            continue
        try:
            driver.add_cookie({"name": name, "value": value, "domain": ".qq.com"})
        except WebDriverException:
            pass


def start_browser(config, driver_path=None):
    driver = create_driver(driver_path, headless=True)
    driver.set_page_load_timeout(30)
    driver.get("https://qzone.qq.com/")
    inject_cookies(driver, config)
    return driver


def close_driver(driver):
    if driver is None:
        return
    try:
        driver.quit()
    except WebDriverException:
        pass


def is_login_page(driver):
    if is_login_url(driver.current_url):
        return True
    try:
        for frame in driver.find_elements(By.CSS_SELECTOR, "iframe#login_frame"):
            source = (frame.get_attribute("src") or "").lower()
            if "ptlogin" in source:
                return True
    except WebDriverException:
        pass
    return False


def get_nickname(button):
    try:
        item = button.find_element(
            By.XPATH, "./ancestor::li[contains(@class, 'f-single')][1]"
        )
        try:
            author = item.find_element(By.CSS_SELECTOR, ".f-single-head a.f-name")
            name = author.text.strip()
            if name:
                return name
        except WebDriverException:
            pass
        return item.find_element(By.CSS_SELECTOR, "a.nickname").text.strip() or "未知用户"
    except WebDriverException:
        return "未知用户"


def button_is_liked(button):
    try:
        return "item-on" in (button.get_attribute("class") or "").split()
    except StaleElementReferenceException:
        return True


def load_feed_items(driver, limit):
    """读取好友动态条目；不足 limit 条时向下滚动加载。"""
    items = driver.find_elements(By.CSS_SELECTOR, "li.f-single")
    for _ in range(MAX_SCROLLS):
        if len(items) >= limit:
            break
        previous = len(items)
        try:
            driver.execute_script(SCROLL_SCRIPT)
        except WebDriverException:
            break
        deadline = time.time() + SCROLL_WAIT
        while time.time() < deadline:
            time.sleep(0.25)
            items = driver.find_elements(By.CSS_SELECTOR, "li.f-single")
            if len(items) > previous:
                break
        else:
            break
    return items[:limit]


def check_feed(driver, qq):
    url = f"https://user.qzone.qq.com/{qq}/infocenter?via=toolbar"
    logger.info("正在加载好友动态")
    driver.get(url)
    if is_login_page(driver):
        raise LoginRequired("登录状态已失效")

    try:
        WebDriverWait(driver, LOGIN_WAIT).until(
            lambda browser: browser.find_elements(By.CSS_SELECTOR, "li.f-single")
        )
    except TimeoutException:
        if is_login_page(driver):
            raise LoginRequired("登录状态已失效")
        logger.warning("没有找到好友动态")
        return 0, 0, 0

    load_feed_items(driver, FEED_LIMIT)

    attempted = set()
    liked_count = 0
    failed_count = 0
    examined = 0
    while True:
        items = driver.find_elements(By.CSS_SELECTOR, "li.f-single")[:FEED_LIMIT]
        examined = len(items)
        target = None
        for item in items:
            try:
                buttons = item.find_elements(By.CSS_SELECTOR, "a.qz_like_btn_v3")
            except StaleElementReferenceException:
                continue
            for button in buttons:
                try:
                    key = button.get_attribute("data-unikey")
                except StaleElementReferenceException:
                    continue
                if key and key not in attempted and not button_is_liked(button):
                    target = button
                    attempted.add(key)
                    break
            if target is not None:
                break
        if target is None:
            break

        nickname = get_nickname(target)
        try:
            driver.execute_script("arguments[0].click()", target)
            WebDriverWait(driver, LIKE_WAIT).until(
                lambda _browser: button_is_liked(target)
            )
            liked_count += 1
            logger.info("点赞成功: %s", nickname)
        except (TimeoutException, WebDriverException):
            failed_count += 1
            logger.warning("点赞失败: %s", nickname)
        time.sleep(1)

    return examined, liked_count, failed_count


def interval_value(value):
    interval = float(value)
    if interval < 5:
        raise argparse.ArgumentTypeError("轮询间隔不能小于 5 秒")
    return interval


def parse_args():
    parser = argparse.ArgumentParser(description="QQ 空间好友动态自动点赞")
    parser.add_argument("--qq", help="QQ 号，首次运行时需要")
    parser.add_argument(
        "--config", type=Path, default=DEFAULT_CONFIG, help="配置文件路径"
    )
    parser.add_argument(
        "--interval", type=interval_value, default=30, help="轮询间隔，默认 30 秒"
    )
    parser.add_argument("--manual-login", action="store_true", help="登录时等待手动操作")
    parser.add_argument("--driver", type=Path, help="本地 chromedriver.exe 路径")
    parser.add_argument("--once", action="store_true", help="只检查一次")
    return parser.parse_args()


def main():
    args = parse_args()
    setup_logging()
    config_path = args.config.resolve()
    driver = None
    try:
        qq = resolve_qq(args.qq, config_path)
        config = ensure_login(qq, config_path, args.manual_login, args.driver)
        driver = start_browser(config, args.driver)

        while True:
            try:
                total, liked, failed = check_feed(driver, qq)
                logger.info(
                    "本轮检查 %s 条动态，点赞 %s 条，失败 %s 条", total, liked, failed
                )
            except LoginRequired:
                logger.info("登录状态已失效，需要重新登录")
                close_driver(driver)
                driver = None
                if not open_login(qq, config_path, args.manual_login, args.driver):
                    raise LoginRequired("重新登录没有完成")
                config = load_config(config_path)
                driver = start_browser(config, args.driver)
                continue
            except WebDriverException as exc:
                logger.warning("浏览器操作失败: %s", exc)
                if not args.once:
                    close_driver(driver)
                    try:
                        driver = start_browser(config, args.driver)
                    except WebDriverException as restart_exc:
                        logger.error("浏览器重启失败: %s", restart_exc)
                        return 1
                    logger.info("浏览器已重新启动")
            if args.once:
                break
            time.sleep(args.interval)
    except (LoginRequired, ValueError, OSError, WebDriverException) as exc:
        logger.error("%s", exc)
        return 1
    except KeyboardInterrupt:
        logger.info("程序已停止")
    finally:
        close_driver(driver)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
