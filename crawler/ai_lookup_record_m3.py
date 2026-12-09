# -*- coding: utf-8 -*-
"""第四轮：记录一条多渠道户数检索结果（支持多来源、多数值、冲突不裁决）。

与第一/二轮不同：这一轮**不挑一个"最终户数"**，而是把每个来源给出的数
原样保留（值 + 单位 + 来源 + URL + 原文片段），由后续使用者自行判断口径。

用法：
  python crawler/ai_lookup_record_m3.py --id <ID> --status found \
      --cand "1050|户|延庆区民政局社区拆分公告|https://...|涉及1050户居民" \
      --cand "3004|套|人民网|https://...|10栋共3004套公租房" \
      --reason "两个来源口径不同，均保留"

  python crawler/ai_lookup_record_m3.py --id <ID> --status not_found \
      --reason "政府公告、百科、房产平台均无该备案项目的独立户数"

  python crawler/ai_lookup_record_m3.py --id <ID> --status ambiguous \
      --cand "2814|户|社区整体|https://...|调整前社区涉及2814户" \
      --reason "只有社区整体户数，无法拆到本备案项目"

  python crawler/ai_lookup_record_m3.py --summary

只追加写（O_APPEND），多进程/多轮安全；同一 id 以最后一行为准。
"""
import argparse
import datetime
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = os.path.join(ROOT, "raw_data", "ai_lookup_m3")
RESULTS = os.path.join(BASE, "results.jsonl")
QUEUE = os.path.join(BASE, "queue.jsonl")


def parse_cand(s):
    parts = s.split("|")
    if len(parts) < 4:
        sys.exit("!! --cand 格式：值|单位|来源|URL|引文(可选)")
    v = parts[0].strip()
    try:
        value = float(v) if "." in v else int(v)
    except ValueError:
        sys.exit("!! --cand 第一个字段必须是数字：" + v)
    return {"value": value, "unit": parts[1].strip() or "户",
            "source": parts[2].strip(), "url": parts[3].strip(),
            "quote": parts[4].strip() if len(parts) > 4 else ""}


def summary():
    done = {}
    if os.path.exists(RESULTS):
        for line in open(RESULTS, encoding="utf-8"):
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
                done[r["id"]] = r
            except Exception:
                continue
    total = 0
    if os.path.exists(QUEUE):
        total = sum(1 for _ in open(QUEUE, encoding="utf-8"))
    import collections
    c = collections.Counter(r["status"] for r in done.values())
    nc = sum(len(r.get("candidates") or []) for r in done.values())
    print("队列 %d 条 / 已查 %d 条 / 剩余 %d 条" % (total, len(done), max(0, total - len(done))))
    print("状态:", dict(c))
    print("保留的候选数值总数:", nc)
    print("有候选值的备案:", sum(1 for r in done.values() if r.get("candidates")))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id")
    ap.add_argument("--status", choices=["found", "not_found", "ambiguous"])
    ap.add_argument("--cand", action="append", default=[])
    ap.add_argument("--reason", default="")
    ap.add_argument("--summary", action="store_true")
    a = ap.parse_args()
    if a.summary:
        summary()
        return
    if not a.id or not a.status:
        sys.exit("!! 需要 --id 与 --status")
    rec = {
        "id": a.id,
        "status": a.status,
        "candidates": [parse_cand(x) for x in a.cand],
        "reason": a.reason,
        "checked_at": datetime.datetime.now().isoformat(timespec="seconds"),
    }
    if a.status == "found" and not rec["candidates"]:
        sys.exit("!! status=found 但没给 --cand")
    os.makedirs(BASE, exist_ok=True)
    line = (json.dumps(rec, ensure_ascii=False) + "\n").encode("utf-8")
    fd = os.open(RESULTS, os.O_WRONLY | os.O_APPEND | os.O_CREAT)
    try:
        os.write(fd, line)
    finally:
        os.close(fd)
    print("已写入", a.id, a.status, len(rec["candidates"]), "个候选值")


if __name__ == "__main__":
    sys.exit(main())
