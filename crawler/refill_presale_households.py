# -*- coding: utf-8 -*-
"""用北京市住建委「新建商品房项目信息公示」为无户数备案补查批准销售套数。

数据源（公开页面，无需登录）：
  查询  http://bjjs.zjw.beijing.gov.cn/eportal/ui?pageId=53618753  (POST)
  详情  pageId=53618754（期房）/ 424476（现房）
  楼盘表在详情页里，字段「批准销售套数」按楼栋列出

口径：公示给的是按预售证/现房证分批的「批准销售套数」，不是小区总户数。
      结果单列输出，不覆盖 beian_master 或简表的「户数」列。

纪律：直连（忽略系统代理）、每个请求成功后休眠 1 秒、5 并发、失败指数退避、
      只抓公开页面、断点续传（按备案编号追加写 state jsonl）。

用法：
  python crawler/refill_presale_households.py --selftest
  python crawler/refill_presale_households.py --limit 20
  python crawler/refill_presale_households.py
  python crawler/refill_presale_households.py --export-only
"""
import argparse
import csv
import json
import os
import random
import re
import sys
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from difflib import SequenceMatcher

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
MASTER = os.path.join(ROOT, "public_data", "processed", "beian_master.csv")
STATE = os.path.join(ROOT, "raw_data", "presale_refill_state.jsonl")
OUT = os.path.join(ROOT, "raw_data", "exports", "预售公示套数补查.csv")

BASE = "http://bjjs.zjw.beijing.gov.cn/eportal/ui"
QUERY_URL = BASE + "?pageId=53618753"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9",
    "Referer": QUERY_URL,
}
DETAIL_PAGE = {2: "53618754", 3: "424476"}
DELAY = 1.0
_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
_lock = threading.Lock()
_page_cache = {}
_cache_lock = threading.Lock()
CACHE_MAX = 3000


def http(url, data=None, retries=3):
    """直连 GET/POST；成功后按抓取纪律休眠；失败指数退避。

    GET 结果做内存缓存：同一小区的多张预售证常指向同一批现房楼盘表，
    避免重复请求政务站点。POST 查询不缓存（每条备案的查询词基本不同）。
    """
    cached = data is None
    key = url
    if cached:
        with _cache_lock:
            if key in _page_cache:
                return _page_cache[key]
    for i in range(retries):
        try:
            req = urllib.request.Request(
                url, data=data, headers=HEADERS, method="POST" if data else "GET")
            raw = _opener.open(req, timeout=30).read()
            text = raw.decode("utf-8", "ignore")
            time.sleep(DELAY)
            if cached:
                with _cache_lock:
                    if len(_page_cache) >= CACHE_MAX:
                        _page_cache.clear()
                    _page_cache[key] = text
            return text
        except Exception:
            if i == retries - 1:
                raise
            time.sleep(3 * (i + 1) + random.random())
    return ""


def strip_tags(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s)).strip()


def query(field, word):
    """按 projectName / txtaddress / developer 检索，返回去重的项目列表。"""
    payload = {"projectName": "", "txtaddress": "", "developer": "",
               "currentPage": "1", "pageSize": "15", "isTrue": ""}
    payload[field] = word
    t = http(QUERY_URL, urllib.parse.urlencode(payload).encode())
    found = {}
    for m in re.finditer(
            r'<a\s[^>]*href=["\']([^"\']*pageId=53618754[^"\']*)["\'][^>]*>(.*?)</a>',
            t, re.S | re.I):
        href, label = m.group(1), strip_tags(m.group(2))
        pid = re.search(r"projectID=(\d+)", href)
        sid = re.search(r"systemID=(\d+)", href)
        if not (pid and sid) or not label:
            continue
        key = (pid.group(1), int(sid.group(1)))
        # 项目名链接通常不是预售证号，取第一个看起来像名称的文本
        if key not in found and not label.startswith("京房售证"):
            found[key] = label
    return [{"projectID": k[0], "systemID": k[1], "name": v} for k, v in found.items()]


def parse_units(t):
    """从楼盘表 HTML 中按楼栋加总「批准销售套数」，排除车库/商业等非住宅。"""
    i = t.find("销售楼号")
    if i < 0:
        i = t.find("批准销售套数")
    seg = t[i:] if i >= 0 else t
    total, buildings = 0, 0
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", seg, re.S | re.I):
        tds = [strip_tags(x) for x in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S | re.I)]
        if len(tds) < 3 or not re.fullmatch(r"\d{1,4}", tds[1]):
            continue
        if not re.search(r"楼|#", tds[0]) or re.search(r"车库|车位|储藏|商业|办公|库房|配套", tds[0]):
            continue
        total += int(tds[1])
        buildings += 1
    return total, buildings


def abs_url(href):
    return urllib.parse.urljoin(BASE, href.replace("&amp;", "&"))


def parse_detail(pid, sid):
    """抓详情页；老项目没有楼盘表时，沿现房销售公示逐层展开取套数。"""
    url = (BASE + "?pageId=" + DETAIL_PAGE.get(sid, "53618754")
           + "&projectID=" + pid + "&systemID=" + str(sid) + "&srcId=1")
    t = http(url)
    plain = strip_tags(t)
    proj = re.search(r"项目名称\s+(\S{2,30})", plain)
    loc = re.search(r"坐落位置\s+(\S{2,60})", plain)
    units, buildings = parse_units(t)
    urls = [url]
    declared = re.search(r"共有\s*(\d+)\s*个楼栋", plain)
    if units == 0:
        # 老项目：期房页只给「批准预售部位」，楼盘表在现房销售公示里
        m = re.search(r'href=["\']([^"\']*pageId=424468[^"\']*)', t)
        if m:
            list_url = abs_url(m.group(1))
            lt = http(list_url)
            urls.append(list_url)
            subs = re.findall(r"pageId=424476&(?:amp;)?projectID=(\d+)&(?:amp;)?systemID=(\d+)", lt)
            for sub, sid2 in list(dict.fromkeys(subs))[:3]:
                sub_url = BASE + "?pageId=424476&projectID=" + sub + "&systemID=" + sid2 + "&srcId=1"
                st = http(sub_url)
                urls.append(sub_url)
                tbl = re.search(r'href=["\']([^"\']*pageId=411617[^"\']*)', st)
                if tbl:
                    tb_url = abs_url(tbl.group(1))
                    tt = http(tb_url)
                    urls.append(tb_url)
                    u, b = parse_units(tt)
                else:
                    u, b = parse_units(st)
                units += u
                buildings += b
    return {
        "projectID": pid, "systemID": sid, "name": proj.group(1) if proj else "",
        "location": loc.group(1) if loc else "", "units": units,
        "buildings": buildings, "declared": int(declared.group(1)) if declared else None,
        "url": " | ".join(urls),
    }


def name_ok(a, b):
    if not a or not b:
        return False
    if a in b or b in a:
        return True
    return SequenceMatcher(None, a, b).ratio() >= 0.5


def addr_ok(detail_loc, beian_addr):
    """备案地址与公示坐落位置是否有 3 字以上共同地名（滑动窗口，避免固定切块漏配）。"""
    if not detail_loc or not beian_addr:
        return False
    s = "".join(re.findall(r"[\u4e00-\u9fa5]", beian_addr))
    loc = "".join(re.findall(r"[\u4e00-\u9fa5]", detail_loc))
    for n in (4, 3):
        for i in range(max(0, len(s) - n + 1)):
            w = s[i:i + n]
            if w in ("北京市", "北京顺义", "顺义区赵"):
                continue
            if w in loc:
                return True
    return False


def terms(r):
    """生成查询词：(字段, 词)，按可靠性排序；先名称，后别名，最后地址。"""
    out = []
    name = (r.get("备案项目名") or "").strip()
    if len(name) >= 2:
        out.append(("projectName", name))
        core = re.sub(r"(小区|家园|花园|公寓|苑|院|城|大厦|广场)$", "", name)
        if core and core != name and len(core) >= 2:
            out.append(("projectName", core))
    lj = (r.get("链家小区名") or "").strip()
    if lj and lj != name and len(lj) >= 2:
        out.append(("projectName", lj))
    addr = (r.get("备案地址") or "").strip()
    addr = re.sub(r"^北京市|^北京", "", addr)
    addr = re.sub(r"^[\u4e00-\u9fa5]{2,4}区", "", addr)
    kw = "".join(re.findall(r"[\u4e00-\u9fa5]", addr))[:8]
    if len(kw) >= 3:
        out.append(("txtaddress", kw))
    seen, res = set(), []
    for f, w in out:
        if (f, w) not in seen:
            seen.add((f, w))
            res.append((f, w))
    return res


def process(r):
    rec = {"备案编号": r["备案编号"], "备案项目名": r["备案项目名"],
           "区": r["区"], "街道": r["街道"], "备案地址": r["备案地址"],
           "状态": "未命中", "命中项目": [], "套数": "-", "备注": ""}
    tried, hits = set(), []
    for field, word in terms(r):
        if (field, word) in tried:
            continue
        tried.add((field, word))
        try:
            candidates = query(field, word)
        except Exception as e:
            rec["备注"] = "查询失败:" + type(e).__name__
            continue
        if not candidates:
            continue
        for c in candidates[:6]:
            pid, sid = c["projectID"], c["systemID"]
            if any(h["projectID"] == pid for h in hits):
                continue
            try:
                d = parse_detail(pid, sid)
            except Exception:
                continue
            ok = (name_ok(c["name"], r.get("备案项目名", ""))
                  or name_ok(d["name"], r.get("链家小区名", ""))
                  or name_ok(c["name"], r.get("链家小区名", ""))
                  or addr_ok(d["location"], r.get("备案地址", "")))
            if ok and d["units"] > 0:
                hits.append(d)
                if len(hits) >= 2:
                    break
        if hits:
            break
    if hits:
        rec["状态"] = "命中"
        rec["命中项目"] = hits
        rec["套数"] = sum(h["units"] for h in hits)
        rec["备注"] = ("%d 个项目/证；楼栋 %d；%s" % (
            len(hits), sum(h["buildings"] for h in hits),
            "含未展开楼栋" if any(h["declared"] and h["declared"] > h["buildings"] for h in hits) else "楼栋已全"))
    return rec


def load_done():
    done = set()
    if os.path.exists(STATE):
        for line in open(STATE, encoding="utf-8"):
            line = line.strip()
            if not line:
                continue
            try:
                done.add(json.loads(line)["备案编号"])
            except Exception:
                continue
    return done


def export():
    rows = {}
    if os.path.exists(STATE):
        for line in open(STATE, encoding="utf-8"):
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
                rows[r["备案编号"]] = r
            except Exception:
                continue
    cols = ["备案编号", "备案项目名", "区", "街道", "备案地址", "状态",
            "批准销售套数", "命中项目数", "公示项目名", "坐落位置", "项目ID", "来源URL", "备注"]
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows.values():
            hs = r.get("命中项目") or []
            w.writerow({
                "备案编号": r["备案编号"], "备案项目名": r["备案项目名"],
                "区": r["区"], "街道": r["街道"], "备案地址": r["备案地址"],
                "状态": r["状态"], "批准销售套数": r.get("套数", "-"),
                "命中项目数": len(hs) if hs else "-",
                "公示项目名": " | ".join(h["name"] for h in hs) if hs else "-",
                "坐落位置": " | ".join(h["location"] for h in hs) if hs else "-",
                "项目ID": " | ".join(h["projectID"] for h in hs) if hs else "-",
                "来源URL": " | ".join(h["url"] for h in hs) if hs else "-",
                "备注": r.get("备注", "") or "-",
            })
    print("导出:", OUT, len(rows), "行")


def selftest():
    print("=== 自检：尚润嘉园（用户给出的例子） ===")
    cs = query("projectName", "尚润嘉园")
    print("查询命中项目:", [(c["projectID"], c["name"], c["systemID"]) for c in cs])
    for c in cs[:2]:
        d = parse_detail(c["projectID"], c["systemID"])
        print("  详情:", {k: d[k] for k in ("name", "location", "units", "buildings", "declared")})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=5)
    ap.add_argument("--export-only", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return
    if a.export_only:
        export()
        return
    rows = list(csv.DictReader(open(MASTER, encoding="utf-8-sig")))

    def ok(v):
        s = (v or "").strip()
        return bool(s) and s not in ("-", "0", "0.0", "无", "未知", "nan")

    # 与简表一致的无户数口径：无链家户数，且 (无 AI 户数 或 为聚合页整小区数)
    targets = [r for r in rows
               if not ok(r["户数"])
               and (not ok(r["AI户数"]) or r["AI户数口径"] == "整小区合计·分区未拆")]
    done = load_done()
    todo = [r for r in targets if r["备案编号"] not in done]
    if a.limit:
        todo = todo[:a.limit]
    print("无户数备案 %d 条，已完成 %d，本次处理 %d" % (len(targets), len(done), len(todo)), flush=True)
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    n = 0
    with open(STATE, "a", encoding="utf-8") as fh, ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = {ex.submit(process, r): r for r in todo}
        for fu in as_completed(futs):
            try:
                rec = fu.result()
            except Exception as e:
                rec = {"备案编号": futs[fu]["备案编号"],
                       "备案项目名": futs[fu]["备案项目名"], "区": futs[fu]["区"],
                       "街道": futs[fu]["街道"], "备案地址": futs[fu]["备案地址"],
                       "状态": "异常", "命中项目": [], "套数": "-",
                       "备注": type(e).__name__}
            with _lock:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                fh.flush()
            n += 1
            if n % 25 == 0:
                print("  进度 %d/%d  最近: %s -> %s %s" % (
                    n, len(todo), rec["备案项目名"], rec["状态"], rec["套数"]), flush=True)
    export()


if __name__ == "__main__":
    sys.exit(main())
