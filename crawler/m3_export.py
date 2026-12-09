# -*- coding: utf-8 -*-
"""第四轮成果登记：合并结果 -> 全量登记表 + 采纳清单（CSV+JSON 双份）+ 回填简表。

口径：
- 基准为政府备案项目，一行一条备案，共 3,496 条无户数备案。
- 采纳值取该条最高置信度且实体核对通过的候选；E 级一律不进采纳列。
- 数值列：有值写原值、实际 0 写 0、无值写 -；全表不出现空单元格。
- CSV 用 UTF-8 BOM，JSON 为 {meta, count, data}。
"""
import csv
import datetime
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)

QUEUE = "raw_data/ai_lookup_m3/queue.jsonl"
MERGED = "raw_data/ai_lookup_m3/merged.jsonl"
SIMPLE = "raw_data/exports/北京小区台账-简版.csv"
OUTDIR = "raw_data/exports"
LEVEL_NAME = {"A": "政府官方", "B": "官媒/政府背景媒体", "C": "百科/权威行业", "D": "房产平台多源互证", "E": "禁止采信口径"}
TAG = {"A": "补查·政府(A)", "B": "补查·官媒(B)", "C": "补查·百科(C)", "D": "补查·平台互证(D)"}

# 链家户数登记为 0、但公开来源明显更准确的备案：只有列在这里的才允许用补查值覆盖 0。
# 其余 0 仍按「实际登记 0 写 0」保留（2026-11-04 定的数值规则）。
ZERO_OVERRIDE = {
    # 首创悦树汇：链家源表户数为 0（占位未填），百科/链家页面/象盒均记 623 户（C 级）
    "1CDF5901D95E4B4DE06000AC01005E2A",
}

EXTRA_COLS = ["楼栋数", "房屋性质", "建成年代", "开发商", "详细地址", "物业公司", "物业费", "街道社区", "备注"]
BASE_COLS = ["备案编号", "小区名称", "区", "街道", "备案地址", "队列优先级", "登记状态",
             "采纳户数", "单位", "置信度", "置信度说明", "采纳来源", "来源URL", "原文引文",
             "候选值个数", "全部候选值", "实体核对", "判定说明", "口径提示"]
COLS = BASE_COLS + EXTRA_COLS + ["其它扩展信息", "登记时间"]


def caveat(quote):
    """对来源表述里的口径特征做可追溯提示（不改动采纳值）。"""
    s = quote or ""
    tags = []
    if "规划户数" in s or "规划" in s and "户" in s:
        tags.append("规划户数口径，非实际入住户数")
    if re.search(r"惠及|涉及|改造", s):
        tags.append("政府改造/社区公告的「涉及N户居民」表述，已核对为该院落或单栋备案整体")
    if "合计" in s and "套" in s:
        tags.append("来源为项目总房源合计")
    if "常住人口" in s or "人口数" in s:
        tags.append("原文同段含人口数，未采信")
    return "；".join(tags) if tags else "-"


def dash(v):
    if v is None:
        return "-"
    if isinstance(v, (int, float)):
        return str(v)
    s = str(v).replace("\r", " ").replace("\n", " ").replace("\t", " ").strip()
    return s if s else "-"


def cand_brief(cs):
    out = []
    for c in cs or []:
        out.append("%s%s(%s·%s)" % (c.get("value"), c.get("unit", "户"),
                                    c.get("confidence", "?"), dash(c.get("source"))[:16]))
    return " | ".join(out) if out else "-"


def main():
    q = {}
    order = []
    for l in open(QUEUE, encoding="utf-8"):
        x = json.loads(l)
        q[x["id"]] = x
        order.append(x["id"])
    m = {}
    for l in open(MERGED, encoding="utf-8"):
        r = json.loads(l)
        m[r["id"]] = r

    rows = []
    for i in order:
        x, r = q[i], m.get(i, {})
        a = r.get("adopted")
        cs = r.get("candidates") or []
        extra = r.get("extra") or {}
        known = set(EXTRA_COLS)
        other = {k: v for k, v in extra.items() if k not in known}
        rec = {
            "备案编号": i, "小区名称": x["name"], "区": x["district"] or "-",
            "街道": x["street"] or "-", "备案地址": x["addr"] or "-",
            "队列优先级": x["priority"], "登记状态": r.get("status", "-"),
            "采纳户数": a["value"] if a else "-",
            "单位": a["unit"] if a else "-",
            "置信度": a["confidence"] if a else "-",
            "置信度说明": LEVEL_NAME.get(a["confidence"], "-") if a else "-",
            "采纳来源": a["source"] if a else "-",
            "来源URL": a.get("url") or "-" if a else "-",
            "原文引文": a.get("quote") or "-" if a else "-",
            "候选值个数": len(cs),
            "全部候选值": cand_brief(cs),
            "实体核对": r.get("entity_check") or "-",
            "判定说明": r.get("reason") or "-",
            "口径提示": caveat(a.get("quote")) if a else "-",
            "其它扩展信息": json.dumps(other, ensure_ascii=False) if other else "-",
            "登记时间": r.get("checked_at") or "-",
        }
        for c in EXTRA_COLS:
            rec[c] = extra.get(c, "-")
        rows.append({c: dash(rec[c]) for c in COLS})

    adopted = [r for r in rows if r["采纳户数"] != "-"]
    adopted.sort(key=lambda r: (r["置信度"], r["区"], r["小区名称"]))

    os.makedirs(OUTDIR, exist_ok=True)
    meta = {
        "生成时间": datetime.datetime.now().isoformat(timespec="seconds"),
        "基准": "政府备案项目（一行一条备案）；本表覆盖简表中户数为 - 的 3,496 条备案",
        "数据源": "raw_data/ai_lookup_m3/merged.jsonl（8 个分片并行检索、逐条大模型判读、按备案区/街道/地址做实体核对）",
        "置信度分级": LEVEL_NAME,
        "采纳规则": "取该条实体核对通过的最高置信度候选；A/B/C 直接采纳；D 需 ≥2 独立源互证且差异 ≤5%；E 级（分批配租、批准销售套数、社区辖区、整盘合计、单栋单期、近名不同项目、人口数）一律不进采纳列",
        "数值口径": "单位「户」或「套」；「套」多来自政府项目建设/房源公示，与房产平台「户数」口径不完全等同，已在原文引文中保留",
        "空值规则": "无值统一写 -；实际 0 写 0；全表无空单元格",
        "登记总数": len(rows),
        "采纳条数": len(adopted),
        "按置信度": {lv: sum(1 for r in adopted if r["置信度"] == lv) for lv in "ABCD"},
        "按状态": {s: sum(1 for r in rows if r["登记状态"] == s) for s in ("found", "ambiguous", "not_found")},
        "注意": "本表数值为公开渠道多源检索所得，非政府统计口径；房产平台 D 级值与政府 A 级值不可混同。完整候选值与原文见 JSON 的 全部候选值 / 原文引文 列。",
    }

    def write_pair(stem, data, m):
        pc = os.path.join(OUTDIR, stem + ".csv")
        with open(pc, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=COLS)
            w.writeheader()
            w.writerows(data)
        pj = os.path.join(OUTDIR, stem + ".json")
        with open(pj, "w", encoding="utf-8") as f:
            json.dump({"meta": m, "count": len(data), "data": data}, f, ensure_ascii=False, indent=1)
        print("  %s  %d 行  %.2f MB" % (pc, len(data), os.path.getsize(pc) / 1e6))
        print("  %s  %.2f MB" % (pj, os.path.getsize(pj) / 1e6))

    print("=== 全量登记表 ===")
    write_pair("户数补查登记-第四轮", rows, meta)
    m2 = dict(meta)
    m2["说明"] = "仅含采纳最高置信度数值的备案，按置信度 A→D、区、名称排序"
    print("=== 采纳清单 ===")
    write_pair("户数采纳清单-第四轮", adopted, m2)

    # 便于直接扫读的纯文本分组清单（不自动打开）
    import collections
    txt = os.path.join(OUTDIR, "户数采纳清单-按区分组.txt")
    lines = [
        "北京小区户数补查 · 采纳清单（第四轮）",
        "生成时间：%s" % meta["生成时间"],
        "基准：政府备案项目，一行一条备案；本清单为原无户数的 3,496 条中采纳到数值的 %d 条" % len(adopted),
        "置信度：A 政府官方 / B 官媒或政府背景媒体 / C 百科或权威行业 / D 房产平台多源互证",
        "格式：小区名称 | 户数/套数 | 来源 | 口径提示（无则省略）",
        "完整字段（URL、原文引文、全部候选值、实体核对、扩展信息）见 户数采纳清单-第四轮.csv",
        "",
    ]
    for lv in "ABCD":
        grp = [r for r in adopted if r["置信度"] == lv]
        lines.append("=" * 78)
        lines.append("%s 级 · %s（%d 条）" % (lv, LEVEL_NAME[lv], len(grp)))
        lines.append("=" * 78)
        bydist = collections.defaultdict(list)
        for r in grp:
            bydist[r["区"]].append(r)
        for dist in sorted(bydist, key=lambda k: (-len(bydist[k]), k)):
            lines.append("  【%s %d 条】" % (dist, len(bydist[dist])))
            for r in bydist[dist]:
                cv = "" if r["口径提示"] == "-" else " | 注：" + r["口径提示"]
                lines.append("    %s | %s %s | %s%s" %
                             (r["小区名称"], r["采纳户数"], r["单位"],
                              r["采纳来源"][:44], cv))
        lines.append("")
    with open(txt, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print("  纯文本分组清单: %s  %.0f KB" % (txt, os.path.getsize(txt) / 1024))

    # 回填简表
    simple = list(csv.DictReader(open(SIMPLE, encoding="utf-8-sig")))
    scols = list(simple[0].keys())
    # 源表里链家户数实际登记 0 的备案：按项目约定保留 0，不回填、不被覆盖
    src_rows = list(csv.DictReader(open("public_data/processed/beian_master.csv", encoding="utf-8-sig")))
    zero_ids = {r["备案编号"] for r in src_rows if (r["户数"] or "").strip() in ("0", "0.0")}
    by_id = {r["备案编号"]: r for r in adopted}
    n = 0
    skipped_zero = []
    for r in simple:
        if r["备案编号"] in zero_ids and r["备案编号"] not in ZERO_OVERRIDE:
            r["户数"], r["户数口径"] = "0", "链家"
            if r["备案编号"] in by_id:
                skipped_zero.append((r["备案编号"], r["小区名称"], by_id[r["备案编号"]]["采纳户数"]))
            continue
        a = by_id.get(r["备案编号"])
        if not a:
            continue
        r["户数"] = a["采纳户数"]
        r["户数口径"] = TAG[a["置信度"]]
        n += 1
    with open(SIMPLE, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=scols)
        w.writeheader()
        w.writerows(simple)
    print("\n=== 简表回填 ===")
    print("  回填条数:", n, " 文件:", SIMPLE)
    print("  0 值放行覆盖（ZERO_OVERRIDE）:",
          [(r["小区名称"], r["户数"], r["户数口径"]) for r in simple if r["备案编号"] in ZERO_OVERRIDE])
    print("  按 0 值规则未回填（补查值仍在登记表中）:", skipped_zero)
    for c in ["户数", "平米均价", "物业费"]:
        z = sum(1 for r in simple if r[c] == "0")
        d = sum(1 for r in simple if r[c] == "-")
        print("  %s: 0值 %d / 无值- %d / 有值 %d / 覆盖率 %.1f%%" %
              (c, z, d, len(simple) - z - d, 100 * (len(simple) - d) / len(simple)))
    print("  三项齐全:", sum(1 for r in simple if all(r[c] != "-" for c in ["户数", "平米均价", "物业费"])))
    blanks = sum(1 for r in simple for c in scols if r[c] is None or r[c].strip() == "")
    print("  空单元格:", blanks)
    print("  户数口径新增标签:", {TAG[lv]: sum(1 for r in simple if r["户数口径"] == TAG[lv]) for lv in "ABCD"})


if __name__ == "__main__":
    main()
