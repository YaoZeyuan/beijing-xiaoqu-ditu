# -*- coding: utf-8 -*-
"""把第四轮户数补查的采纳值写进两版备案主表。

写入对象：
    raw_data/exports/beian_master.csv          自用版，10,496 行
    public_data/processed/beian_master.csv     公开版，10,495 行

写入口径：
    · AI户数 = 采纳户数；AI户数口径 = 单条备案（本轮已按 E 级规则剔掉整盘合计/分批配租）
    · 新增列 AI户数置信度，记 A/B/C/D 分级，公开版不带这列就等于把百科和平台值混同
    · AI来源 写采纳来源页面；备注追加一行来历，已存在则不再重复追加
    · 覆盖既有 AI户数 的（多为早期轮的「整小区合计·分区未拆」）在备注里写明原值

顺带重建 public_data/processed/beian_master.json（{meta, count, data}）与
dictionary.csv 里受影响的几行填充率。
"""
import csv
import json
import os
import sys
from collections import Counter

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)

ADOPTED = "raw_data/exports/户数采纳清单-第四轮.csv"
MASTERS = ["raw_data/exports/beian_master.csv", "public_data/processed/beian_master.csv"]
PUB_CSV = "public_data/processed/beian_master.csv"
PUB_JSON = "public_data/processed/beian_master.json"
DICT = "public_data/dictionary.csv"

NEW_COL = "AI户数置信度"
NEW_MEANING = ("AI户数的来源可信度分级：A 政府官方 / B 官媒或政府背景媒体 / "
               "C 百科或权威行业 / D 房产平台多源互证；空表示该值来自早期轮次，未做分级")
MARK = "AI户数第四轮"


def load_adopted():
    out = {}
    with open(ADOPTED, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            out[r["备案编号"]] = r
    return out


def patch(path, adopted):
    with open(path, encoding="utf-8-sig", newline="") as f:
        rd = csv.DictReader(f)
        cols = list(rd.fieldnames)
        rows = list(rd)
    if NEW_COL not in cols:
        cols.insert(cols.index("AI户数口径") + 1, NEW_COL)
    for r in rows:
        r.setdefault(NEW_COL, "")

    hit = replaced = 0
    for r in rows:
        a = adopted.get(r["备案编号"])
        if not a:
            continue
        val = a["采纳户数"]
        old = (r.get("AI户数") or "").strip()
        r["AI户数"] = val
        r["AI户数口径"] = "单条备案"
        r[NEW_COL] = a["置信度"]
        if (a.get("来源URL") or "-").strip() not in ("", "-"):
            r["AI来源"] = a["来源URL"].strip()
        note = r.get("备注") or ""
        if MARK in note:
            continue
        if old and old != val:
            tail = "%s：取本备案自身户数 %s（%s级·%s），原值 %s 为所在小区合计，已替换" % (
                MARK, val, a["置信度"], a["采纳来源"], old)
            replaced += 1
        elif (r.get("户数") or "").strip() in ("0", "0.0"):
            tail = "%s：链家侧登记为 0（占位未填），百科/链家页面/象盒互证 %s 户，按 %s 采用（%s级·%s）" % (
                MARK, val, val, a["置信度"], a["采纳来源"])
        else:
            tail = "%s：%s（%s级·%s）" % (MARK, val, a["置信度"], a["采纳来源"])
        r["备注"] = (note + "；" + tail) if note.strip() else tail
        hit += 1

    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    print("  %-46s %d 行 × %d 列 | 写入 %d 条（覆盖旧值 %d）" %
          (path, len(rows), len(cols), hit, replaced))
    return rows, cols


def rebuild_public_json(rows, cols):
    with open(PUB_JSON, encoding="utf-8") as f:
        old = json.load(f)
    meta = old.get("meta", {})
    meanings = meta.get("字段说明", {})
    meanings["AI户数"] = "AI 网上检索到的户数（户），来源页面见 AI来源，可信度见 AI户数置信度"
    meanings[NEW_COL] = NEW_MEANING
    meta["字段说明"] = {c: meanings.get(c, "") for c in cols}
    meta["generated"] = "2026-11-05"
    meta["ai户数分布"] = {
        "有AI户数": sum(1 for r in rows if (r.get("AI户数") or "").strip()),
        "按口径": dict(Counter(r["AI户数口径"] for r in rows if (r.get("AI户数") or "").strip())),
        "按置信度": dict(Counter(r[NEW_COL] for r in rows if (r.get(NEW_COL) or "").strip())),
    }
    with open(PUB_JSON, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"meta": meta, "count": len(rows), "data": rows}, f,
                  ensure_ascii=False, indent=1)
    print("  %s  %d 行  %.1f MB" % (PUB_JSON, len(rows), os.path.getsize(PUB_JSON) / 1e6))


def patch_dictionary(rows):
    with open(DICT, encoding="utf-8-sig", newline="") as f:
        rd = csv.DictReader(f)
        cols = list(rd.fieldnames)
        drows = list(rd)

    def rate(col):
        n = sum(1 for r in rows if (r.get(col) or "").strip())
        return "%d%%" % round(100 * n / len(rows))

    upd = {"AI户数": rate("AI户数"), "AI户数口径": rate("AI户数口径"),
           NEW_COL: rate(NEW_COL), "AI来源": rate("AI来源")}
    have = {d["字段"] for d in drows if d["文件"] == "processed/beian_master"}
    for d in drows:
        if d["文件"] == "processed/beian_master":
            if d["字段"] in upd:
                d["含义"] = d["含义"].replace("来源与链接见备注", "来源页面见 AI来源，可信度见 AI户数置信度") \
                    if d["字段"] == "AI户数" else d["含义"]
                d["填充率"] = upd[d["字段"]]
    if NEW_COL not in have:
        idx = max(i for i, d in enumerate(drows)
                  if d["文件"] == "processed/beian_master" and d["字段"] == "AI户数口径")
        drows.insert(idx + 1, {"文件": "processed/beian_master", "字段": NEW_COL,
                               "含义": NEW_MEANING, "填充率": upd[NEW_COL]})
    with open(DICT, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(drows)
    print("  %s  更新 %d 个字段的填充率" % (DICT, len(upd)))


def main():
    adopted = load_adopted()
    print("第四轮采纳 %d 条" % len(adopted))
    pub_rows = pub_cols = None
    for p in MASTERS:
        rows, cols = patch(p, adopted)
        if p == PUB_CSV:
            pub_rows, pub_cols = rows, cols
    rebuild_public_json(pub_rows, pub_cols)
    patch_dictionary(pub_rows)

    for c in ("AI户数", "AI户数置信度"):
        n = sum(1 for r in pub_rows if (r.get(c) or "").strip())
        print("  公开版 %s 有值 %d 条（%.1f%%）" % (c, n, 100 * n / len(pub_rows)))
    print("  公开版 AI户数 覆盖：户数 %d + AI户数 %d = %d 条（%.1f%%）" % (
        sum(1 for r in pub_rows if (r.get("户数") or "").strip()),
        sum(1 for r in pub_rows if (r.get("AI户数") or "").strip()),
        sum(1 for r in pub_rows if (r.get("户数") or "").strip() or (r.get("AI户数") or "").strip()),
        100 * sum(1 for r in pub_rows
                  if (r.get("户数") or "").strip() or (r.get("AI户数") or "").strip()) / len(pub_rows)))


if __name__ == "__main__":
    main()
