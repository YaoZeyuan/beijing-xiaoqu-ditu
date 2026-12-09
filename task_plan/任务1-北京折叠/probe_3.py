# -*- coding: utf-8 -*-
import json, io, sys, collections
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
pj = json.load(open("web/public/data/projects.json", encoding="utf-8"))
rows = pj["projects"]
print("feeMax==20 的小区:", sum(1 for r in rows if r.get("feeMax") == 20))
print("feeMax>20 的小区:", sum(1 for r in rows if r.get("feeMax") and r["feeMax"] > 20))
print("feeMax>20 样例:", [(r["name"], r["feeMin"], r["feeMax"]) for r in rows if r.get("feeMax") and r["feeMax"] > 20][:6])
print("fee==20 的小区:", sum(1 for r in rows if r.get("fee") == 20))
print("区间上限=20 且下限<3 的小区(疑似钳位):", sum(1 for r in rows if r.get("feeMax") == 20 and r.get("feeMin") and r["feeMin"] < 3))
print("未标注街道小区数:", sum(1 for r in rows if r.get("street") == "未标注街道"))
print("年份<1950:", [(r["name"], r["year"]) for r in rows if r.get("year") and r["year"] < 1950][:10])
print("年份>2025:", [(r["name"], r["year"]) for r in rows if r.get("year") and r["year"] > 2025][:10])
print("区域分布:", collections.Counter(r["district"] for r in rows).most_common())
print("hh 口径:", collections.Counter(str(r.get("hhScope")) for r in rows).most_common())
print("hhKey 非空:", sum(1 for r in rows if r.get("hhKey")), " 重复 hhKey:", sum(v - 1 for v in collections.Counter(r["hhKey"] for r in rows if r.get("hhKey")).values() if v > 1))
