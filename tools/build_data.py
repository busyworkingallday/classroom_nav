"""把 data/courses_raw.csv（課程網）、data/buildings.csv（大樓代碼和位置）、data/pois.csv（餐廳、自習區）、data/osm_campus.json（OpenStreetMap
道路和大樓輪廓）轉成主程式讀的四個 CSV，加上畫地圖用的 data/map_shapes.json。

只取光復校區 [GF]。走路的圖用 OSM 的步道、樓梯、車道：路口是點、兩個路口之間的整段路是一條 edge（秒數＝實際長度 ÷ 1.2
公尺/秒，樓梯 ×1.5）。每棟大樓一個點，接到離大樓輪廓最近的路口；教室接在自己大樓的點上，上下樓用固定秒數估。
用法：python tools/build_data.py
"""
import csv
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from src.models import PERIODS  # noqa: E402

DATA = ROOT / "data"
DAY = {"M": 1, "T": 2, "W": 3, "R": 4, "F": 5, "S": 6, "U": 7}
ALIAS = {"AB": ("A", -1), "F": ("HB", None)}  # 綜合一館地下室算綜合一館 B1；F 是人社二館舊代碼
SKIP = {"PE"}
OSM_NAME = {"AD": "中正堂", "HB": "人社二舘", "EV": "環境工程"}  # buildings.csv 名稱和 OSM 不同的大樓  # 體育課場地，不是教室
WALK = 1.2       # 公尺/秒，一般走路
STEPS = 1.5      # 樓梯比平路慢的倍數（估計）
WALKABLE = {"footway", "service", "steps", "corridor", "tertiary", "tertiary_link", "path", "unclassified",
            "residential", "pedestrian", "track", "secondary", "living_street"}
ENTER = 20       # 從大樓門口走到一樓教室的秒數（估計）
PER_FLOOR = 18   # 每上下一層多的秒數（估計）
SEG = re.compile(r"([MTWRFSU0-9yznabcd]+)-(.+)\[GF\]")


def parse_floor(rest):
    """教室代碼去掉大樓代碼後剩的部分 → 樓層；猜不出回傳 None。"""
    rest = rest.lstrip("-")
    if rest[:1] in ("B", "b"):
        return -1
    if rest.upper().startswith("PC"):
        return 1  # shortcut: 電腦教室（例如 CS-PC2）課程網沒寫樓層，先當一樓，有人確認再改
    m = re.match(r"(\d)\d\d", rest)
    if m:
        return int(m.group(1)) or 1  # shortcut: 0 開頭（例如 015）當一樓，實際可能是地下或夾層
    return None


def parse_time(t):
    """'M34W2' → [(1, ['3','4']), (3, ['2'])]"""
    out, day = [], None
    for ch in t:
        if ch in DAY:
            day = DAY[ch]
            out.append((day, []))
        elif day is not None:
            out[-1][1].append(ch)
    return out


def runs(codes):
    """節次代碼拆成連續的 (起, 迄) 段。"""
    idx = sorted(PERIODS.index(c) for c in set(codes) if c in PERIODS)
    out = []
    for i in idx:
        if out and i == out[-1][1] + 1:
            out[-1][1] = i
        else:
            out.append([i, i])
    return [(PERIODS[a], PERIODS[b]) for a, b in out]


def build_walk_graph(blds, used, xy, proj):
    """OSM 道路 → 路口圖（兩個路口之間的路縮成一條 edge），再接上每棟大樓。回傳 (nodes, edges, shapes)。"""
    osm = json.load(open(DATA / "osm_campus.json", encoding="utf-8"))["elements"]
    ways, outlines = [], []
    for e in osm:
        pts = [(round(g["lat"], 7), round(g["lon"], 7)) for g in e.get("geometry", [])]
        tags = e.get("tags", {})
        if len(pts) < 2:
            continue
        if "building" in tags:
            outlines.append((tags.get("name", ""), [proj(*q) for q in pts]))
        elif tags.get("highway") in WALKABLE:
            ways.append((tags["highway"], pts))
    # 路口：被兩條以上的路用到、或是路的端點
    use = defaultdict(int)
    for _, pts in ways:
        for i, q in enumerate(pts):
            use[q] += 2 if i in (0, len(pts) - 1) else 1
    junction = {q for q, n in use.items() if n >= 2}
    best = {}  # (路口a, 路口b) → (秒數, 形狀)
    for kind, pts in ways:
        seg = [pts[0]]
        for q in pts[1:]:
            seg.append(q)
            if q in junction:
                xy_seg = [proj(*s) for s in seg]
                length = sum(math.dist(xy_seg[i], xy_seg[i + 1]) for i in range(len(xy_seg) - 1))
                cost = length / WALK * (STEPS if kind == "steps" else 1)
                a, b = seg[0], seg[-1]
                if a != b:
                    key = (a, b) if a < b else (b, a)
                    shape = xy_seg if key[0] == a else xy_seg[::-1]
                    if key not in best or cost < best[key][0]:
                        best[key] = (cost, shape)
                seg = [q]
    adj = defaultdict(set)
    for a, b in best:
        adj[a].add(b)
        adj[b].add(a)
    # 只留最大的連通區
    seen, comps = set(), []
    for s in adj:
        if s in seen:
            continue
        comp, stack = set(), [s]
        while stack:
            u = stack.pop()
            if u not in comp:
                comp.add(u)
                stack += [v for v in adj[u] if v not in comp]
        seen |= comp
        comps.append(comp)
    main = max(comps, key=len)
    ids = {q: f"P{i:04d}" for i, q in enumerate(sorted(main))}
    pxy = {q: proj(*q) for q in main}
    nodes = [(ids[q], "戶外", 1, round(pxy[q][0], 1), round(pxy[q][1], 1), "path") for q in sorted(main)]
    edges, edge_shapes = [], {}
    for (a, b), (cost, shape) in best.items():
        if a in main and b in main:
            edges.append((ids[a], ids[b], math.ceil(cost)))
            edge_shapes[f"{ids[a]}|{ids[b]}"] = [[round(x, 1), round(y, 1)] for x, y in shape]
    # 大樓：①名字對到 OSM 輪廓（OSM_NAME 是名字不同的別名）②包含大樓座標、或邊線在 15 公尺內的輪廓
    # ③都沒有就不配輪廓，大樓點放在 buildings.csv 的座標（地圖上畫成一個方塊）。接到離大樓最近的路口
    def centroid(poly):
        return sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly)

    def edge_dist(pt, poly):
        best_d = math.inf
        for (ax, ay), (bx, by) in zip(poly, poly[1:]):
            dx, dy = bx - ax, by - ay
            seg = dx * dx + dy * dy
            k = 0 if seg == 0 else max(0, min(1, ((pt[0] - ax) * dx + (pt[1] - ay) * dy) / seg))
            best_d = min(best_d, math.hypot(pt[0] - ax - k * dx, pt[1] - ay - k * dy))
        return best_d

    def inside(pt, poly):
        hit = False
        for (ax, ay), (bx, by) in zip(poly, poly[1:]):
            if (ay > pt[1]) != (by > pt[1]) and pt[0] < ax + (pt[1] - ay) * (bx - ax) / (by - ay):
                hit = not hit
        return hit

    bld_shapes = []
    taken = set()
    for c in used:
        name = OSM_NAME.get(c, blds[c]["name"])
        cand = [o for o in outlines if o[0] and (o[0] == name or name in o[0] or o[0] in name)]
        if not cand:
            cand = [o for o in outlines if inside(xy[c], o[1])]
        if not cand:
            near = [o for o in outlines if edge_dist(xy[c], o[1]) <= 15]
            cand = [min(near, key=lambda o: edge_dist(xy[c], o[1]))] if near else []
        poly = cand[0][1] if cand else None
        if poly is None:
            print(f"  {c} {blds[c]['name']}：OSM 沒有輪廓，只畫一個點")
            cx, cy = xy[c]
            nodes.append((f"BLD_{c}", c, 1, round(cx, 1), round(cy, 1), "building"))
            door = min(main, key=lambda q: math.dist(pxy[q], (cx, cy)))
            cost = math.ceil(math.dist((cx, cy), pxy[door]) / WALK)
            edges.append((ids[door], f"BLD_{c}", cost))
            edge_shapes[f"{ids[door]}|BLD_{c}"] = [[round(pxy[door][0], 1), round(pxy[door][1], 1)],
                                                   [round(cx, 1), round(cy, 1)]]
            continue
        if id(poly) in taken:
            raise SystemExit(f"{c} 配到的輪廓已經被別棟用了，請在 OSM_NAME 指定")
        taken.add(id(poly))
        cx, cy = centroid(poly)
        door = min(main, key=lambda q: min(math.dist(pxy[q], p) for p in poly))
        gap = min(math.dist(pxy[door], p) for p in poly)
        nodes.append((f"BLD_{c}", c, 1, round(cx, 1), round(cy, 1), "building"))
        cost = math.ceil(math.dist((cx, cy), pxy[door]) / WALK)  # 從路口走進大樓中心
        edges.append((ids[door], f"BLD_{c}", cost))
        edge_shapes[f"{ids[door]}|BLD_{c}"] = [[round(pxy[door][0], 1), round(pxy[door][1], 1)],
                                               [round(cx, 1), round(cy, 1)]]
        bld_shapes.append({"code": c, "name": name, "door_gap_m": round(gap, 1),
                           "pts": [[round(x, 1), round(y, 1)] for x, y in poly]})
    # 餐廳、自習區（data/pois.csv，手選自 OSM）：一個點，接到最近的路口
    pois = []
    for r in csv.DictReader(open(DATA / "pois.csv", encoding="utf-8")):
        x, y = proj(float(r["lat"]), float(r["lon"]))
        door = min(main, key=lambda q: math.dist(pxy[q], (x, y)))
        nodes.append((r["name"], "戶外", 1, round(x, 1), round(y, 1), "poi"))
        edges.append((ids[door], r["name"], math.ceil(math.dist((x, y), pxy[door]) / WALK)))
        pois.append({"name": r["name"], "kind": r["kind"]})
    shapes = {
        "buildings": bld_shapes,
        "pois": pois,
        "others": [[[round(x, 1), round(y, 1)] for x, y in poly] for _, poly in outlines if id(poly) not in taken],
        "roads": [{"kind": k, "pts": [[round(v, 1) for v in proj(*q)] for q in pts]} for k, pts in ways],
        "edges": edge_shapes,
    }
    return nodes, edges, shapes


def main():
    blds = {r["code"]: r for r in csv.DictReader(open(DATA / "buildings.csv", encoding="utf-8"))}
    codes = sorted(list(blds) + list(ALIAS), key=len, reverse=True)
    lat0 = sum(float(b["lat"]) for b in blds.values()) / len(blds)
    lon0 = sum(float(b["lon"]) for b in blds.values()) / len(blds)
    xy = {c: ((float(b["lon"]) - lon0) * math.cos(math.radians(lat0)) * 111320,
              (float(b["lat"]) - lat0) * 110540) for c, b in blds.items()}

    rooms, occ, skipped = {}, [], defaultdict(int)
    for r in csv.DictReader(open(DATA / "courses_raw.csv", encoding="utf-8")):
        limit = int(r["num_limit"] or 0)
        if not 0 < limit < 999:  # 9999 代表不限人數，改用實際修課人數
            limit = int(r["reg_num"] or 0)
        for seg in r["cos_time"].split(","):
            m = SEG.fullmatch(seg.strip())
            if not m:
                continue
            room = m.group(2)
            code = next((c for c in codes if room.startswith(c)), None)
            if code is None or room in SKIP:
                skipped[room] += 1
                continue
            bld, fixed_floor = ALIAS.get(code, (code, None))
            floor = fixed_floor if fixed_floor is not None else parse_floor(room[len(code):])
            if floor is None:
                skipped[room] += 1
                continue
            info = rooms.setdefault(room, {"building": bld, "floor": floor, "cap": 0})
            if limit > info["cap"]:
                info["cap"] = limit
            for day, cs in parse_time(m.group(1)):
                for a, b in runs(cs):
                    occ.append((room, day, a, b, r["cos_cname"]))

    used = sorted({v["building"] for v in rooms.values()})
    proj = lambda lat, lon: ((lon - lon0) * math.cos(math.radians(lat0)) * 111320, (lat - lat0) * 110540)
    nodes, edge_rows, shapes = build_walk_graph(blds, used, xy, proj)
    room_rows = []
    bxy = {n[1]: (n[3], n[4]) for n in nodes if n[5] == "building"}
    for rid in sorted(rooms):
        v = rooms[rid]
        x, y = bxy[v["building"]]
        nodes.append((rid, v["building"], v["floor"], x, y, "room"))
        edge_rows.append((f"BLD_{v['building']}", rid, ENTER + PER_FLOOR * abs(v["floor"] - 1)))
        room_rows.append((rid, v["building"], v["floor"], v["cap"] or 30, rid, 1))

    def write(name, header, rows):
        with open(DATA / name, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(header.split(","))
            w.writerows(rows)
    write("nodes.csv", "node_id,building,floor,x,y,kind", nodes)
    write("edges.csv", "a,b,cost", edge_rows)
    write("rooms.csv", "room_id,building,floor,capacity,node_id,capacity_estimated", room_rows)
    write("occupancy.csv", "room_id,day,start_period,end_period,course", occ)
    with open(DATA / "map_shapes.json", "w", encoding="utf-8") as f:
        json.dump(shapes, f, ensure_ascii=False, separators=(",", ":"))
    print(f"大樓 {len(used)} 棟、教室 {len(rooms)} 間、上課時段 {len(occ)} 筆、"
          f"路口 {sum(1 for n in nodes if n[5] == 'path')} 個、地圖 edge {len(edge_rows)} 條")
    if skipped:
        print("略過（不是光復校區的教室或代碼看不懂）：", dict(skipped))


if __name__ == "__main__":
    main()
