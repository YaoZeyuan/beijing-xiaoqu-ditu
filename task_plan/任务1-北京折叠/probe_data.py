# -*- coding: utf-8 -*-
"""任务1-北京折叠：先摸清数据底账，给方案和问题清单提供依据。
只读，不改动任何数据文件。
"""
import json, os, sys, io, glob
from collections import Counter, defaultdict

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def fill(rows, key):
    n = 0
    for r in rows:
        v = r.get(key)
        if v is None:
            continue
        s = str(v).strip()
        if s in ("", "-", "[]", "None", "null"):
            continue
        n += 1
    return n


def num(v):
    try:
        s = str(v).strip().replace(",", "")
        if s in ("", "-", "None", "null"):
            return None
        x = float(s)
        return x
    except Exception:
        return None


def section(t):
    print("\n" + "=" * 70)
    print(t)
    print("=" * 70)


# ---------- 1. 小区级主表 ----------
section("1. public_data/processed/xiaoqu.json（小区级主表）")
d = load(os.path.join(ROOT, "public_data/processed/xiaoqu.json"))
rows = d["data"] if isinstance(d, dict) else d
print("meta:", json.dumps(d.get("meta", {}), ensure_ascii=False)[:400] if isinstance(d, dict) else "-")
print("行数:", len(rows))
print("字段:", list(rows[0].keys()))
for k in ["小区id", "区", "街道", "户数", "建成年代", "居住类物业费", "链家单价2019",
          "物业费", "是否住宅", "备案项目数", "物业服务收费方式", "房屋性质", "链家单价2018"
          if "链家单价2018" in rows[0] else "链家单价2019"]:
    if k in rows[0]:
        print(f"  {k:14s} 填充 {fill(rows,k):5d} / {len(rows)}  ({fill(rows,k)/len(rows)*100:.1f}%)")

# 是否住宅分布
print("是否住宅:", Counter(str(r.get("是否住宅")) for r in rows).most_common())

# 三项指标同时齐备的覆盖率（以住宅为限）
def ok3(r):
    return (num(r.get("居住类物业费")) is not None
            and num(r.get("户数")) is not None
            and num(r.get("建成年代")) is not None)

res = [r for r in rows if str(r.get("是否住宅")) != "否"]
print(f"住宅小区 {len(res)} 个；三项齐备(物业费+户数+建成年代) {sum(1 for r in res if ok3(r))} 个")
print("有链家单价2019 且住宅:", sum(1 for r in res if num(r.get("链家单价2019"))))

# 物业费分布
fees = [num(r.get("居住类物业费")) for r in res]
fees = [f for f in fees if f is not None]
fees.sort()
if fees:
    print(f"居住类物业费 n={len(fees)} min={fees[0]} med={fees[len(fees)//2]} p90={fees[int(len(fees)*0.9)]} max={fees[-1]}")
    print("  >20 元档:", sum(1 for f in fees if f > 20), " =0 档:", sum(1 for f in fees if f == 0))

ys = [num(r.get("建成年代")) for r in res]
ys = [int(y) for y in ys if y is not None]
ys.sort()
if ys:
    print(f"建成年代 n={len(ys)} min={ys[0]} med={ys[len(ys)//2]} max={ys[-1]}")
    print("  1990 以前:", sum(1 for y in ys if y < 1990), " 2020 以后:", sum(1 for y in ys if y > 2020))
    print("  年代分布(十年):", Counter((y // 10) * 10 for y in ys).most_common())

hs = [num(r.get("户数")) for r in res]
hs = [h for h in hs if h is not None]
hs.sort()
if hs:
    print(f"户数 n={len(hs)} min={hs[0]} med={hs[len(hs)//2]} p90={hs[int(len(hs)*0.9)]} max={hs[-1]}")
    print("  户数=0:", sum(1 for h in hs if h == 0), " >10000:", sum(1 for h in hs if h > 10000))

# 街道覆盖
st = Counter(str(r.get("街道")).strip() for r in res)
badd = {k: v for k, v in st.items() if k in ("", "-", "None")}
print(f"街道为空的住宅小区: {sum(badd.values())} 条")
print(f"涉及街道数(住宅): {len(st - Counter())} ；Top5: {st.most_common(5)}")

# ---------- 2. 街道边界 ----------
section("2. web/public/data/streets/*.json（街道边界）")
tot = 0
names = set()
for p in sorted(glob.glob(os.path.join(ROOT, "web/public/data/streets/*.json"))):
    g = load(p)
    feats = g.get("features", [])
    tot += len(feats)
    props0 = feats[0]["properties"] if feats else {}
    for f in feats:
        pr = f.get("properties", {})
        nm = pr.get("name") or pr.get("NAME") or pr.get("街道") or pr.get("乡镇")
        names.add(str(nm).strip())
    print(f"  {os.path.basename(p):15s} {len(feats):4d} 个面  props={list(props0.keys())}")
print(f"边界要素合计 {tot}，去重名称 {len(names)}")

# 匹配率
xq_names = [str(r.get("街道")).strip() for r in rows]
xq_names = [n for n in xq_names if n and n not in ("-", "None")]
def norm(n):
    for suf in ("街道", "地区", "镇", "乡"):
        if n.endswith(suf):
            return n[: -len(suf)]
    return n
bn = {norm(n) for n in names}
exact = sum(1 for n in xq_names if n in names)
fuzzy = sum(1 for n in xq_names if n not in names and norm(n) in bn)
print(f"街道名精确命中边界: {exact}/{len(xq_names)} ({exact/len(xq_names)*100:.1f}%)")
print(f"去后缀后命中: 另 {fuzzy}，合计 {(exact+fuzzy)/len(xq_names)*100:.1f}%")
miss = Counter(n for n in xq_names if n not in names and norm(n) not in bn)
print(f"仍画不出边界的街道(小区数): {miss.most_common(12)}  合计 {sum(miss.values())} 个小区")

# ---------- 3. 前端 projects.json ----------
section("3. web/public/data/projects.json（前端数据）")
pj = load(os.path.join(ROOT, "web/public/data/projects.json"))
prow = pj["data"] if isinstance(pj, dict) else pj
print("行数:", len(prow))
print("字段:", list(prow[0].keys()))
for k in prow[0].keys():
    print(f"  {k:16s} 填充 {fill(prow,k):5d} / {len(prow)} ({fill(prow,k)/len(prow)*100:.1f}%)")
print("样例:", json.dumps(prow[0], ensure_ascii=False)[:600])
print("元数据 dataset.json:", json.dumps(load(os.path.join(ROOT, "web/public/data/dataset.json")), ensure_ascii=False)[:600])
