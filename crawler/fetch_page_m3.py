# -*- coding: utf-8 -*-
"""第四轮辅助：按已知 URL 批量抓页面正文，交给大模型判读具体套数。

边界（重要）：
  - **不负责检索**。URL 由大模型通过检索工具获得，本脚本只抓已确定的落地页。
    直接脚本化调搜索引擎实测不可靠（搜狗验证码、百度安全验证、Bing 空壳结果）。
  - **不负责判定数字**。脚本只把含「户/套/户数/总户数」的候选句子抽出来，
    具体是不是该备案项目的户数、单位口径、要不要采信，由大模型判读。

用法：
  python crawler/fetch_page_m3.py --url "https://baike.baidu.com/item/..." \
      --url "https://www.people.com.cn/..." --tag 百湾家园

  python crawler/fetch_page_m3.py --urls-file urls.txt --tag batch01

输出：stdout 打印每个 URL 的标题与候选句；同时追加写
      raw_data/ai_lookup_m3/pages.jsonl（断点/复用）。
"""
import argparse
import datetime
import html
import json
import os
import re
import sys
import time
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "raw_data", "ai_lookup_m3", "pages.jsonl")
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,"
              "image/webp,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Accept-Encoding": "identity",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
}
DELAY = 1.0

# 候选句：必须同时含数字与 户/套/房源 等关键词
KEY = re.compile(r"(?:总户数|户数|房源|套数|\d+\s*(?:户|套)|共计房屋|入住)")


def fetch(url):
    """直连优先，失败再走环境代理；每请求成功后休眠 1 秒。"""
    last = None
    for no_proxy in (True, False):
        try:
            op = (urllib.request.build_opener(urllib.request.ProxyHandler({}))
                  if no_proxy else urllib.request.build_opener())
            raw = op.open(urllib.request.Request(url, headers=HEADERS), timeout=25).read()
            time.sleep(DELAY)
            m = re.search(rb"charset=[\"']?([\w-]+)", raw[:3000], re.I)
            enc = m.group(1).decode("ascii", "ignore") if m else "utf-8"
            try:
                return raw.decode(enc, "ignore")
            except LookupError:
                return raw.decode("utf-8", "ignore")
        except Exception as e:
            last = e
    raise last


def to_text(t):
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", t, flags=re.S | re.I)
    t = re.sub(r"<[^>]+>", " ", t)
    return re.sub(r"\s+", " ", html.unescape(t)).strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", action="append", default=[])
    ap.add_argument("--urls-file")
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    urls = list(a.url)
    if a.urls_file:
        urls += [x.strip() for x in open(a.urls_file, encoding="utf-8")
                 if x.strip() and not x.startswith("#")]
    if not urls:
        sys.exit("!! 需要 --url 或 --urls-file")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    for u in urls:
        try:
            t = fetch(u)
            plain = to_text(t)
            title = re.search(r"<title[^>]*>(.*?)</title>", t, re.S | re.I)
            title = to_text(title.group(1)) if title else ""
            sents = [s.strip() for s in re.split(r"[。；;！!?？\n]", plain)
                     if KEY.search(s) and re.search(r"\d", s) and 8 <= len(s) <= 260]
            # 去重并限长，避免 JS 噪音
            seen, picked = set(), []
            for s in sents:
                if s not in seen:
                    seen.add(s)
                    picked.append(s)
                if len(picked) >= 25:
                    break
            rec = {"url": u, "tag": a.tag, "title": title,
                   "bytes": len(t), "candidates": picked,
                   "fetched_at": datetime.datetime.now().isoformat(timespec="seconds")}
            with open(OUT, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            print("\n=== %s | %s | %d 字节 ===" % (a.tag or "-", title[:60], len(t)))
            for s in picked:
                print("  ·", s[:220])
        except Exception as e:
            print("!! 抓取失败", u, type(e).__name__, str(e)[:100])


if __name__ == "__main__":
    sys.exit(main())
