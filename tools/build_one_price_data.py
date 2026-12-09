#!/usr/bin/env python3
"""Build the public One Price view from the repository's published CSVs."""

import csv
import json
import re
import statistics
from collections import Counter, defaultdict
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

from build_streets import wgs84_to_gcj02


ROOT = Path(__file__).resolve().parents[1]
PUBLIC_DATA = ROOT / "public_data"
OUTPUT = ROOT / "web" / "public" / "data" / "one-price.json"
FEE_LIMIT_CENTS = 2000
HISTOGRAM_STEP_CENTS = 50
GROUP_MIN_SIZE = 30
INITIAL_EXTREMES_PER_SIDE = 3
MIN_PAIR_COUNT = 500
PRESENTATION_FEE_CENTS = 230


@dataclass(frozen=True)
class Community:
    name: str
    district: str
    year: int | None
    households: int | None
    fee_cents: int
    price: int
    longitude: float | None
    latitude: float | None


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as source:
        yield from csv.DictReader(source)


def positive_number(text):
    if not text:
        return None
    try:
        number = Decimal(text)
    except InvalidOperation:
        return None
    return number if number.is_finite() and number > 0 else None


def historical_prices():
    prices = {}
    for year in (2018, 2019):
        for row in rows(PUBLIC_DATA / "raw" / f"lianjia_{year}.csv"):
            community_id = row["community_id"]
            price = positive_number(row["参考均价"])
            if community_id and price is not None:
                prices[community_id] = max(price, prices.get(community_id, 0))
    return prices


def building_year(text):
    match = re.search(r"(?<!\d)(?:19\d{2}|20[0-2]\d)(?!\d)", text or "")
    if match and int(match[0]) <= 2026:
        return int(match[0])
    return None


def map_coordinates(row):
    longitude = positive_number(row["经度"])
    latitude = positive_number(row["纬度"])
    if longitude is None or latitude is None:
        return None, None
    if not (115 <= longitude <= 118 and 39 <= latitude <= 42):
        return None, None
    # The published CSV uses WGS84 and the existing district layer uses GCJ-02.
    longitude, latitude = wgs84_to_gcj02(float(longitude), float(latitude))
    return round(longitude, 4), round(latitude, 4)


def load_communities(prices):
    fees = []
    communities = []
    for row in rows(PUBLIC_DATA / "processed" / "xiaoqu.csv"):
        if row["是否住宅"] != "是" or row["备案登记完整"] != "是":
            continue
        fee = positive_number(row["居住类物业费"])
        if fee is None or fee * 100 > FEE_LIMIT_CENTS:
            continue
        fee_cents = int((fee * 100).to_integral_value(rounding=ROUND_HALF_UP))
        if fee_cents == 0:
            continue
        fees.append(fee_cents)

        # A comparison needs a reliable match to a single community.
        if row["匹配置信度"] not in {"high", "medium"} or row["链家为聚合页"] == "是":
            continue
        price = prices.get(row["链家小区id"])
        if price is None:
            continue
        households = positive_number(row["户数"])
        longitude, latitude = map_coordinates(row)
        communities.append(Community(
            name=row["小区名"],
            district=row["区"],
            year=building_year(row["建成年代"]),
            households=int(households) if households is not None else None,
            fee_cents=fee_cents,
            price=int(price.to_integral_value(rounding=ROUND_HALF_UP)),
            longitude=longitude,
            latitude=latitude,
        ))
    return fees, communities


def fee_histogram(fees):
    bin_count = FEE_LIMIT_CENTS // HISTOGRAM_STEP_CENTS
    counts = Counter(min(fee // HISTOGRAM_STEP_CENTS, bin_count - 1) for fee in fees)
    return [
        {
            "low": index * HISTOGRAM_STEP_CENTS / 100,
            "high": (index + 1) * HISTOGRAM_STEP_CENTS / 100,
            "count": counts[index],
        }
        for index in range(bin_count)
    ]


def community_details(community):
    return {
        "name": community.name,
        "district": community.district,
        "year": community.year,
        "households": community.households,
        "price": community.price,
        "lng": community.longitude,
        "lat": community.latitude,
    }


def has_card_details(community):
    return community.year is not None and community.households is not None


def fee_group(fee_cents, communities, per_side):
    ranked = sorted(communities, key=lambda community: community.price)
    quantiles = statistics.quantiles((item.price for item in ranked), n=10, method="inclusive")
    p10, p50, p90 = quantiles[0], quantiles[4], quantiles[8]
    lower = sorted(ranked[:per_side], key=has_card_details, reverse=True)
    upper = sorted(reversed(ranked[-per_side:]), key=has_card_details, reverse=True)
    pairs = []
    # Rotate the lower end after each pass so consecutive pairs change both cards.
    for rotation in range(per_side):
        for index, high in enumerate(upper):
            low = lower[(index + rotation) % per_side]
            pairs.append({
                "a": community_details(high),
                "b": community_details(low),
                "gap": round(high.price / low.price, 2),
            })
    return {
        "fee": fee_cents / 100,
        "n": len(ranked),
        "p10": round(p10),
        "p50": round(p50),
        "p90": round(p90),
        "idi": round(p90 / p10, 2),
        "pairs": pairs,
    }


def build_data():
    fees, communities = load_communities(historical_prices())
    pooled_by_fee = defaultdict(list)
    for community in communities:
        pooled_by_fee[community.fee_cents].append(community)
    pools = {fee: pool for fee, pool in pooled_by_fee.items() if len(pool) >= GROUP_MIN_SIZE}
    group_count = len(pools)

    # Expand by the same factor for every group and keep the two tails disjoint.
    max_per_side = min((len(pool) // 2 for pool in pools.values()), default=0)
    per_side = next((
        size for size in range(INITIAL_EXTREMES_PER_SIDE, max_per_side + 1)
        if group_count * size ** 2 >= MIN_PAIR_COUNT
    ), None)
    if per_side is None:
        raise ValueError(f"Too few eligible comparisons to reach {MIN_PAIR_COUNT} pairs")

    groups = [fee_group(fee, pools[fee], per_side) for fee in sorted(pools)]
    default_fee = min(pools, key=lambda fee: abs(fee - PRESENTATION_FEE_CENTS))
    correlation = statistics.correlation(
        [community.fee_cents for community in communities],
        [community.price for community in communities],
    )
    return {
        "summary": {
            "feeSampleCount": len(fees),
            "feeMedian": statistics.median(fees) / 100,
            "priceSampleCount": len(communities),
            "pairCount": sum(len(group["pairs"]) for group in groups),
            "initialPairCount": group_count * INITIAL_EXTREMES_PER_SIDE ** 2,
            "groupCount": group_count,
            "groupMinSize": GROUP_MIN_SIZE,
            "extremesPerSide": per_side,
            "correlation": round(correlation, 4),
            "defaultFee": default_fee / 100,
            "coordinateSystem": "GCJ-02",
        },
        "histogram": fee_histogram(fees),
        "groups": groups,
        "points": [
            [community.fee_cents / 100, community.price, community.year, community.longitude, community.latitude]
            for community in communities
        ],
    }


if __name__ == "__main__":
    result = build_data()
    data = json.dumps(result, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    OUTPUT.write_text(data + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(result["summary"], ensure_ascii=False))
