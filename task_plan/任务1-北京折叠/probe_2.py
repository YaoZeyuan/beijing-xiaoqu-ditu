# -*- coding: utf-8 -*-
"""第二轮摸底：为「问题清单」提供数据证据。只读。"""
import json, io, sys, collections, glob, statistics as st
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

pj = json.load(open("web/public/data/projects.json", encoding="utf-8"))
rows = pj["projects"]

def has(v):
    return v is not None and str(v).strip() not in ("", "-", "None", "null")

print("=" * 70, "\nA. 物业费口径（多档取最高会怎样）")
multi = [r for r in rows if r.get("feeMin") is not None and r.get("feeMax") is not None and r["feeMax"] > r["feeMin"]]
print(f"有区间且最高!=最低的小区: {len(multi)}")
print(f"fee(现有多档中位/主值) 与 feeMax 差距 >0.5 元: {sum(1 for r in multi if r['feeMax']-r['fee']>0.5)}")
ex = sorted(multi, key=lambda r: -(r["feeMax"] - r["fee"]))[:8]
for r in ex:
    print(f"   {r['district']} {r['street']} {r['name']}: fee={r['fee']} min={r['feeMin']} max={r['feeMax']} tiers={r['feeTiers']} hh={r['hh']}")

print("\n" + "=" * 70, "\nB. 户数加权的代价：有户数的小区占比")
tot = len(rows)
print(f"总数 {tot}  fee有效 {sum(1 for r in rows if r.get('feeOk'))}  hh {sum(1 for r in rows if r.get('hh'))}  year {sum(1 for r in rows if r.get('year'))}  price {sum(1 for r in rows if r.get('price'))}")
all4 = [r for r in rows if r.get("feeOk") and r.get("hh") and r.get("year") and r.get("price")]
print(f"四项齐备(可做完整合影) {len(all4)} ({len(all4)/tot*100:.1f}%)")
# 户数加权时，无户数小区只能被丢弃 —— 若按街道统计丢弃比例
bystreet = collections.defaultdict(list)
for r in rows:
    bystreet[(r["district"], r["street"])].append(r)
dropped = []
for k, lst in bystreet.items():
    withhh = [r for r in lst if r.get("hh")]
    dropped.append((k, len(lst), len(withhh)))
print(f"街道数 {len(bystreet)}")
print("全街道无一个户数的小区:", [k for k, n, w in dropped if w == 0])
print("户数覆盖<50% 的街道数:", sum(1 for _, n, w in dropped if n and w / n < 0.5))

print("\n" + "=" * 70, "\nC. 户数加权 vs 简单平均：差异有多大")
def wavg(lst, vf, wf):
    num = den = 0.0
    for r in lst:
        v = vf(r); w = wf(r)
        if v is None or w is None or w <= 0: continue
        num += v * w; den += w
    return num / den if den else None

diffs = []
for k, lst in bystreet.items():
    fees = [r["fee"] for r in lst if r.get("feeOk")]
    if len(fees) < 5: continue
    simple = sum(fees) / len(fees)
    w = wavg(lst, lambda r: r["fee"] if r.get("feeOk") else None, lambda r: r.get("hh"))
    if w is None: continue
    diffs.append((k, simple, w, abs(w - simple) / simple))
diffs.sort(key=lambda x: -x[3])
print(f"样本街道 {len(diffs)}（>=5 个有效物业费）")
print("加权后变化最大的 8 个街道：")
for k, s, w, d in diffs[:8]:
    print(f"   {k[0]}{k[1]}: 简单均值 {s:.2f} -> 加权 {w:.2f}  ({(w-s)/s*100:+.0f}%)")
print(f"中位变化幅度 {st.median(d for *_, d in diffs)*100:.1f}%   超过 ±20% 的街道 {sum(1 for *_, d in diffs if d>0.2)}")

print("\n" + "=" * 70, "\nD. 建成年代分布（决定「越老越高」的映射区间）")
ys = [r["year"] for r in rows if r.get("year")]
ys.sort()
print(f"n={len(ys)} min={ys[0]} p1={ys[int(len(ys)*.01)]} med={st.median(ys)} p99={ys[int(len(ys)*.99)]} max={ys[-1]}")
dec = collections.Counter((y // 10) * 10 for y in ys)
for k in sorted(dec):
    print(f"   {k}s: {dec[k]:5d}  {'#' * (dec[k] // 60)}")
print("缺失(year 为空):", sum(1 for r in rows if not r.get("year")))
w = wavg(rows, lambda r: r.get("year"), lambda r: r.get("hh"))
print(f"全市户数加权平均建成年份: {w:.1f}" if w else "—")

print("\n" + "=" * 70, "\nE. 房价分布")
ps = [r["price"] for r in rows if r.get("price")]
ps.sort()
print(f"n={len(ps)} min={ps[0]} p1={ps[int(len(ps)*.01)]} med={st.median(ps)} p99={ps[int(len(ps)*.99)]} max={ps[-1]}")
print("单价 > 200000 的:", sum(1 for p in ps if p > 200000), " < 10000 的:", sum(1 for p in ps if p < 10000))
print("priceSrc:", collections.Counter(str(r.get("priceSrc")) for r in rows).most_common())
print("hhSrc:", collections.Counter(str(r.get("hhSrc")) for r in rows).most_common())

print("\n" + "=" * 70, "\nF. 街道级成图可行性（每街道有效样本）")
cnt_fee = collections.Counter(k for k, l in bystreet.items() for _ in [0] if sum(1 for r in l if r.get("feeOk")) >= 3)
print("有效物业费小区 >=3 的街道:", sum(1 for k, l in bystreet.items() if sum(1 for r in l if r.get("feeOk")) >= 3))
print("有效物业费小区 ==0 的街道:", [k for k, l in bystreet.items() if not any(r.get("feeOk") for r in l)])
print("有效房价 ==0 的街道:", [k for k, l in bystreet.items() if not any(r.get("price") for r in l)])
print("有年份 ==0 的街道:", [k for k, l in bystreet.items() if not any(r.get("year") for r in l)])
# 户数加权后街道总户数
hc = [(k, sum(r["hh"] for r in l if r.get("hh"))) for k, l in bystreet.items()]
hc.sort(key=lambda x: -x[1])
print("户数 Top5 街道:", [(k[1], v) for k, v in hc[:5]])
print("户数最小 5 个街道:", [(k[1], v) for k, v in hc[-5:]])
