# -*- coding: utf-8 -*-
"""按「区+街道」复合键精确核对边界匹配率，与现有前端 streetItems 的匹配逻辑一致。"""
import json, io, sys, collections, glob, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

pj = json.load(open("web/public/data/projects.json", encoding="utf-8"))
rows = pj["projects"]
SUFFIX = ("街道", "地区", "镇", "乡")


def core(s):
    s = (s or "").strip()
    for suf in SUFFIX:
        if s.endswith(suf):
            return s[: -len(suf)]
    return s


geo = {}
for p in glob.glob("web/public/data/streets/*.json"):
    d = os.path.basename(p)[:-5]
    geo[d] = json.load(open(p, encoding="utf-8"))["features"]

pairs = collections.defaultdict(int)
for r in rows:
    pairs[(r["district"], r["street"])] += 1
print(f"(区,街道) 组合 {len(pairs)} 个；街道名去重 {len({k[1] for k in pairs})} 个")

covered_pairs = []
missing_pairs = []
for (d, s), n in pairs.items():
    feats = geo.get(d, [])
    names = {f["properties"]["name"] for f in feats}
    if s in names and s != "未标注街道":
        covered_pairs.append((d, s, n))
        continue
    bycore = collections.defaultdict(list)
    for nm in names:
        bycore[core(nm)].append(nm)
    cand = bycore.get(core(s), [])
    if s != "未标注街道" and len(cand) == 1:
        covered_pairs.append((d, s, n))
    else:
        missing_pairs.append((d, s, n, cand))

tot = sum(pairs.values())
cov = sum(n for _, _, n in covered_pairs)
print(f"能画出的组合 {len(covered_pairs)}/{len(pairs)}  = {len(covered_pairs)/len(pairs)*100:.1f}%")
print(f"能画出的小区 {cov}/{tot} = {cov/tot*100:.1f}%")
print(f"画不出的组合 {len(missing_pairs)}，涉及小区 {tot-cov} 个 ({(tot-cov)/tot*100:.1f}%)")
print("画不出的清单：")
for d, s, n, cand in sorted(missing_pairs, key=lambda x: -x[2]):
    print(f"   {d} {s}: {n} 个小区  候选={cand}")

# 边界里有面但数据里没有的街道
print("\n边界有面但无小区数据的街道：")
for d, feats in sorted(geo.items()):
    used = set()
    names = {f["properties"]["name"] for f in feats}
    for (dd, s), n in pairs.items():
        if dd != d:
            continue
        if s in names:
            used.add(s)
        else:
            bycore = collections.defaultdict(list)
            for nm in names:
                bycore[core(nm)].append(nm)
            c = bycore.get(core(s), [])
            if len(c) == 1:
                used.add(c[0])
    extra = names - used
    if extra:
        print(f"   {d}: {len(extra)} 个 -> {sorted(extra)[:6]}")
