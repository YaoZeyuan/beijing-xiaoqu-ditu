# -*- coding: utf-8 -*-
import json, io, sys, collections, glob, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

pj = json.load(open("web/public/data/projects.json", encoding="utf-8"))
rows = pj["projects"]
print("projects 行数:", len(rows))
print("字段:", list(rows[0].keys()))
print("样例:", json.dumps(rows[0], ensure_ascii=False))
print("带 feeTiers 的:", sum(1 for r in rows if r.get("feeTiers")))
for r in rows[:400]:
    if r.get("feeTiers"):
        print("feeTiers 样例:", json.dumps(r, ensure_ascii=False))
        break


def has(v):
    if v is None:
        return False
    s = str(v).strip()
    return s not in ("", "-", "None", "null")


def num(v):
    if not has(v):
        return None
    try:
        return float(str(v).replace(",", ""))
    except Exception:
        return None


# 三项指标齐备
def fee_ok(r):
    f = num(r.get("fee"))
    return f is not None and 0 < f <= 20


n_fee = sum(1 for r in rows if fee_ok(r))
n_hh = sum(1 for r in rows if num(r.get("hh")) is not None)
n_y = sum(1 for r in rows if num(r.get("year")) is not None)
n_p = sum(1 for r in rows if num(r.get("price")) is not None)
print(f"fee(0<f<=20) {n_fee}  hh {n_hh}  year {n_y}  price {n_p}")
for combo in [
    ("三项 fee+hh+year", lambda r: fee_ok(r) and num(r.get("hh")) is not None and num(r.get("year")) is not None),
    ("fee+hh+year+price", lambda r: fee_ok(r) and num(r.get("hh")) is not None and num(r.get("year")) is not None and num(r.get("price")) is not None),
    ("hh+year+price(不含fee)", lambda r: num(r.get("hh")) is not None and num(r.get("year")) is not None and num(r.get("price")) is not None),
]:
    print(f"  {combo[0]}: {sum(1 for r in rows if combo[1](r))}")

# 街道覆盖
st = collections.Counter(r.get("street") for r in rows)
print("街道数:", len(st), "空街道:", st.get(None, 0) + st.get("-", 0))
print("Top5:", st.most_common(5))
print("街道下小区数分布: 1-5:", sum(1 for k, v in st.items() if 0 < v <= 5),
      " 6-20:", sum(1 for k, v in st.items() if 5 < v <= 20),
      " >20:", sum(1 for k, v in st.items() if v > 20))
print("小于3个小区的街道数:", sum(1 for k, v in st.items() if 0 < v < 3))

# 边界名匹配（用 projects 的 street）
names = set()
for p in glob.glob("web/public/data/streets/*.json"):
    g = json.load(open(p, encoding="utf-8"))
    for f in g["features"]:
        names.add(str(f["properties"]["name"]).strip())


def norm(n):
    for suf in ("街道", "地区", "镇", "乡"):
        if n.endswith(suf):
            return n[: -len(suf)]
    return n


bn = {norm(n) for n in names}
exact = sum(1 for k in st if k and k in names)
fuzzy = sum(1 for k in st if k and k not in names and norm(k) in bn)
print(f"街道名(projects): 精确 {exact}/{len(st)}，去后缀后 +{fuzzy}，合计 {(exact+fuzzy)/len(st)*100:.1f}%")
miss = [(k, v) for k, v in st.items() if k and k not in names and norm(k) not in bn]
miss.sort(key=lambda x: -x[1])
print("缺边界街道数:", len(miss), "涉及小区:", sum(v for _, v in miss))
print("缺口 Top10:", miss[:10])

# 重名街道（同名跨区）
by_name = collections.defaultdict(set)
for r in rows:
    if r.get("street"):
        by_name[r["street"]].add(r.get("district"))
dup = {k: v for k, v in by_name.items() if len(v) > 1}
print("跨区重名街道:", dup)

# 区级：每个区的街道数
print("每区街道数:", {d: len({r.get("street") for r in rows if r.get("district") == d}) for d in pj["meta"]["districts"]})
