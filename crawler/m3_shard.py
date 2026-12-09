# -*- coding: utf-8 -*-
"""把 m3 队列按 seq 取模切成 N 片，供并行代理分头检索。

每片内部仍按原优先级降序，保证高命中概率的条目先跑。
  python crawler/m3_shard.py --parts 8
"""
import argparse
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = os.path.join(ROOT, "raw_data", "ai_lookup_m3")
SHARDS = os.path.join(BASE, "shards")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--parts", type=int, default=8)
    a = ap.parse_args()
    os.makedirs(SHARDS, exist_ok=True)
    q = [json.loads(l) for l in open(os.path.join(BASE, "queue.jsonl"), encoding="utf-8") if l.strip()]
    buckets = [[] for _ in range(a.parts)]
    for x in q:
        buckets[(x["seq"] - 1) % a.parts].append(x)
    for i, b in enumerate(buckets, 1):
        b.sort(key=lambda x: (-x["priority"], x["seq"]))
        p = os.path.join(SHARDS, "queue_part_%02d.jsonl" % i)
        with open(p, "w", encoding="utf-8") as f:
            for x in b:
                f.write(json.dumps(x, ensure_ascii=False) + "\n")
        hi = sum(1 for x in b if x["priority"] >= 30)
        print("part %02d: %d 条（高优先级 %d 条）-> %s" % (i, len(b), hi, p))


if __name__ == "__main__":
    main()
