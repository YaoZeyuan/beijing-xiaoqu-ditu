# -*- coding: utf-8 -*-
"""导出「第四轮覆盖早期轮 AI户数」的对照表，供人工复核。

背景：第四轮补查采纳的 361 条里，有 84 条命中的备案在更早的轮次里已经有
一个 AI户数（口径多为「整小区合计·分区未拆」）。本轮按「本备案自身户数」优先，
把这 84 条替换掉了，原值只留在备注里。这个脚本把两边摊平成一张表。

输出：raw_data/exports/户数覆盖对照-第四轮.csv（UTF-8 BOM）
"""
import csv
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)

MASTER = "public_data/processed/beian_master.csv"
REG = "raw_data/exports/户数补查登记-第四轮.csv"
OUT = "raw_data/exports/户数覆盖对照-第四轮.csv"

OLD_RE = re.compile(r"原值\s*(\d+)\s*为所在小区合计")
# 备注里早期轮留下的依据片段，形如「AI小区补查：所在小区合计 2734 户，……（来源：xxx）」
BASIS_RE = re.compile(r"AI小区补查[：:](.+?)(?:（来源|［|AI户数第四轮|$)", re.S)

COLS = [
    "序号", "备案编号", "备案项目名", "区", "街道", "备案地址",
    "链家小区名", "共享该链家的备案数",
    "原AI户数", "新采纳户数", "原值÷新值", "均分参考(旧值÷共享数)", "新值占均分比",
    "新值置信度", "新值口径", "采纳来源", "来源URL",
    "复核提示", "第四轮判定说明", "原文引文", "原值依据", "原值依据链接",
    "备案登记完整", "备注",
]

URL_RE = re.compile(r"https?://[A-Za-z0-9\-._~:/?#\[\]@!$&'()*+,;=%]+")


def pct(a, b):
    return "%.2f" % (a / b) if b else "-"


def main():
    with open(MASTER, encoding="utf-8-sig", newline="") as f:
        master = list(csv.DictReader(f))
    with open(REG, encoding="utf-8-sig", newline="") as f:
        reg = {r["备案编号"]: r for r in csv.DictReader(f)}

    out = []
    for r in master:
        note = r.get("备注") or ""
        m = OLD_RE.search(note)
        if not m:
            continue
        old = int(m.group(1))
        new = int(float(r["AI户数"])) if (r.get("AI户数") or "").strip() else 0
        shared = int(float(r["共享该链家的备案数"] or 0))
        avg = round(old / shared) if shared else 0

        basis = BASIS_RE.search(note)
        basis_txt = re.sub(r"https?://\S+", "", basis.group(1)).strip(" ，,；;") if basis else ""
        basis_txt = re.sub(r"\s+", " ", basis_txt)[:220]

        # 复核提示：只标方向相反和差异极端的，其余留空，避免整列都填满
        flags = []
        if new > old:
            flags.append("新值大于旧值，旧值可能才是单条口径")
        elif old and new * 10 < old:
            flags.append("新值不足旧值的 1/10")

        d = reg.get(r["备案编号"], {})
        out.append({
            "备案编号": r["备案编号"],
            "备案项目名": r["备案项目名"],
            "区": r["区"],
            "街道": r["街道"],
            "备案地址": r["备案地址"],
            "链家小区名": r["链家小区名"],
            "共享该链家的备案数": shared,
            "原AI户数": old,
            "新采纳户数": new,
            "原值÷新值": pct(old, new) if new else "-",
            "均分参考(旧值÷共享数)": avg,
            "新值占均分比": pct(new, avg),
            "新值置信度": r.get("AI户数置信度", ""),
            "新值口径": r.get("AI户数口径", ""),
            "采纳来源": d.get("采纳来源", ""),
            "来源URL": r.get("AI来源", ""),
            "复核提示": "；".join(flags),
            "第四轮判定说明": re.sub(r"\s+", " ", d.get("判定说明", ""))[:300],
            "原文引文": re.sub(r"\s+", " ", d.get("原文引文", ""))[:300],
            "原值依据": basis_txt,
            "原值依据链接": (URL_RE.search(note).group(0) if URL_RE.search(note) else ""),
            "备案登记完整": {"1": "是", "0": "否"}.get(
                (r["备案登记完整"] or "").strip(), r["备案登记完整"]),
            "备注": note,
        })

    for r in out:
        for k in ("街道", "备案地址", "复核提示"):
            r[k] = r[k] or "-"

    out.sort(key=lambda x: (x["区"], -float(x["原值÷新值"]) if x["原值÷新值"] != "-" else 0))
    for i, r in enumerate(out, 1):
        r["序号"] = i

    with open(OUT, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(out)

    print("导出", len(out), "条 ->", OUT)
    from collections import Counter
    print("置信度", Counter(r["新值置信度"] for r in out).most_common())
    print("方向", Counter(("新值小于旧值" if float(r["原值÷新值"]) > 1 else "新值大于旧值")
                        for r in out if r["原值÷新值"] != "-").most_common())
    big = [r for r in out if r["原值÷新值"] != "-" and float(r["原值÷新值"]) >= 5]
    print("旧值是新区 5 倍以上", len(big), [r["备案项目名"] for r in big[:8]])
    print("复核提示非空", sum(1 for r in out if r["复核提示"]))


if __name__ == "__main__":
    main()
