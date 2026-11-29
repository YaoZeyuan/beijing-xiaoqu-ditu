# -*- coding: utf-8 -*-
import json, io, sys, collections
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
d = json.load(open("public_data/processed/xiaoqu.json", encoding="utf-8"))
rows = d["data"]
print("建成年代 样例:", collections.Counter(str(r["建成年代"])[:6] for r in rows).most_common(8))
print("物业费 类型:", collections.Counter(type(r["物业费"]).__name__ for r in rows))
print("居住类物业费 样例:", [r["居住类物业费"] for r in rows[:10]])
print("户数 样例:", [r["户数"] for r in rows[:10]])
print("备案项目数 分布:", collections.Counter(str(r["备案项目数"]) for r in rows).most_common(6))
print("链家单价2019 样例:", [r["链家单价2019"] for r in rows[:8]])
pj = json.load(open("web/public/data/projects.json", encoding="utf-8"))
print("projects.json type:", type(pj).__name__, "len:", len(pj))
first = pj[0] if isinstance(pj, list) else pj
print("keys:", list(first.keys()) if isinstance(first, dict) else first)
print("sample:", json.dumps(first, ensure_ascii=False)[:900])
