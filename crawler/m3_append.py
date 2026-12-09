# -*- coding: utf-8 -*-
"""第四轮分片写盘：从 stdin 读 JSONL（一行一条结果），校验后追加到分片文件。

用法：
  python crawler/m3_append.py --part 1 <<'JSON'
  {"id":"...","status":"found","adopted":{...},"candidates":[...],"extra":{},"entity_check":"...","reason":"..."}
  {"id":"...","status":"not_found","adopted":null,"candidates":[],"reason":"..."}
  JSON

  python crawler/m3_append.py --part 1 --progress

只追加写（O_APPEND），多进程安全；同一 id 以最后一行为准。
"""
import argparse
import datetime
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = os.path.join(ROOT, "raw_data", "ai_lookup_m3", "shards")
LEVELS = {"A", "B", "C", "D", "E"}
STATUSES = {"found", "not_found", "ambiguous"}
UNITS = {"户", "套"}


def path(part):
    return os.path.join(BASE, "results_part_%02d.jsonl" % part)


def read_done(part):
    done = {}
    p = path(part)
    if os.path.exists(p):
        for line in open(p, encoding="utf-8"):
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
                done[r["id"]] = r
            except Exception:
                continue
    return done


def check_cand(c, tag):
    if not isinstance(c, dict):
        raise ValueError(tag + " 必须是对象")
    v = c.get("value")
    if not isinstance(v, (int, float)) or isinstance(v, bool) or v <= 0:
        raise ValueError(tag + " 的 value 必须是正数")
    if c.get("unit") not in UNITS:
        raise ValueError(tag + " 的 unit 必须是 户 或 套")
    if c.get("confidence") not in LEVELS:
        raise ValueError(tag + " 的 confidence 必须是 A/B/C/D/E")
    if not c.get("source"):
        raise ValueError(tag + " 缺 source")
    if not c.get("quote"):
        raise ValueError(tag + " 缺 quote（原文片段）")


def validate(r):
    if r.get("id") not in (None, "") and not isinstance(r.get("id"), str):
        raise ValueError("id 必须是字符串")
    if not r.get("id"):
        raise ValueError("缺 id")
    if r.get("status") not in STATUSES:
        raise ValueError("status 必须是 found/not_found/ambiguous")
    cands = r.get("candidates") or []
    if not isinstance(cands, list):
        raise ValueError("candidates 必须是数组")
    for i, c in enumerate(cands):
        check_cand(c, "candidates[%d]" % i)
    ad = r.get("adopted")
    if ad is not None:
        check_cand(ad, "adopted")
        if ad["confidence"] == "E":
            raise ValueError("E 级数值不得进入 adopted")
        if not any(c["value"] == ad["value"] and c["unit"] == ad["unit"]
                   and c["source"] == ad["source"] for c in cands):
            raise ValueError("adopted 必须出现在 candidates 中（值/单位/来源一致）")
        if r["status"] != "found":
            raise ValueError("有 adopted 时 status 必须为 found")
    elif r["status"] == "found":
        raise ValueError("status=found 必须有 adopted")
    if not r.get("reason"):
        raise ValueError("缺 reason")
    if not isinstance(r.get("extra") or {}, dict):
        raise ValueError("extra 必须是对象")
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", type=int, required=True)
    ap.add_argument("--progress", action="store_true")
    a = ap.parse_args()
    os.makedirs(BASE, exist_ok=True)
    if a.progress:
        done = read_done(a.part)
        import collections
        c = collections.Counter(v["status"] for v in done.values())
        n = sum(len(v.get("candidates") or []) for v in done.values())
        ad = sum(1 for v in done.values() if v.get("adopted"))
        print("part %02d: 已查 %d 条 / found %d / ambiguous %d / not_found %d / 采纳 %d / 候选值 %d"
              % (a.part, len(done), c["found"], c["ambiguous"], c["not_found"], ad, n))
        return
    raw = sys.stdin.read().strip()
    if not raw:
        sys.exit("!! stdin 为空")
    # 支持 JSONL，也支持一个 JSON 数组
    if raw.startswith("["):
        try:
            recs = json.loads(raw)
        except Exception as e:
            sys.exit("!! JSON 解析失败: %s" % e)
    else:
        recs = []
        for line in raw.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                recs.append(json.loads(line))
            except Exception as e:
                sys.exit("!! JSONL 第 %d 行解析失败: %s" % (len(recs) + 1, e))
    out = []
    for i, r in enumerate(recs):
        try:
            r = validate(r)
        except Exception as e:
            sys.exit("!! 第 %d 条校验失败: %s" % (i + 1, e))
        r["checked_at"] = datetime.datetime.now().isoformat(timespec="seconds")
        r["part"] = a.part
        out.append(json.dumps(r, ensure_ascii=False) + "\n")
    p = path(a.part)
    fd = os.open(p, os.O_WRONLY | os.O_APPEND | os.O_CREAT)
    try:
        os.write(fd, "".join(out).encode("utf-8"))
    finally:
        os.close(fd)
    print("part %02d 写入 %d 条，累计 %d 条" % (a.part, len(out), len(read_done(a.part))))


if __name__ == "__main__":
    sys.exit(main())
