"""合成資料（benchmark 和測試共用）：時段、大樓地圖、距離表。src/ 裡只有這支准用 random。"""
import math
import random

from .graph import WALK_SPEED_MAX, CampusGraph


def make_slots(k, seed=0):
    """產生 k 個依 start 排好、互不重疊、互不相連的 (start, end) 整數區間。

    時間複雜度：O(k)
    空間複雜度：O(k)
    """
    rng = random.Random(seed)
    slots, t = [], 0
    for _ in range(k):
        t += rng.randint(1, 3)
        e = t + rng.randint(0, 2)
        slots.append((t, e))
        t = e + 1
    return slots


def make_campus(buildings, floors, rooms_per_floor, seed=0):
    """產生合成校園：每棟每層一條走廊、教室接在走廊上、兩端樓梯連上下層、各棟一樓用戶外路串起來。

    每條 edge 的秒數 ≥ 估計值，輸出一定通過 validate()。節點數約 buildings × floors × (2 × rooms_per_floor + 1)。
    時間複雜度：O(V)
    空間複雜度：O(V)
    """
    if buildings < 1 or floors < 1 or rooms_per_floor < 1:
        raise ValueError("buildings、floors、rooms_per_floor 都要 ≥ 1")
    rng = random.Random(seed)
    g = CampusGraph()

    def walk(a, b):
        _, _, xa, ya, _ = g.info(a)
        _, _, xb, yb, _ = g.info(b)
        return math.ceil(math.hypot(xa - xb, ya - yb) / WALK_SPEED_MAX * rng.uniform(1.0, 1.5))

    for b in range(buildings):
        name = f"B{b}"
        bx = b * (rooms_per_floor * 10 + 50)
        for f in range(1, floors + 1):
            prev = None
            for i in range(rooms_per_floor):
                h, r = f"{name}_{f}_h{i}", f"{name}_{f}_r{i}"
                g.add_node(h, name, f, bx + i * 10, 0, "hall")
                g.add_node(r, name, f, bx + i * 10, 8, "room")
                g.add_edge(h, r, walk(h, r))
                if prev is not None:
                    g.add_edge(prev, h, walk(prev, h))
                prev = h
            s = f"{name}_{f}_s"
            g.add_node(s, name, f, bx + rooms_per_floor * 10, 0, "stair")
            g.add_edge(prev, s, walk(prev, s))
            if f > 1:  # 走廊兩端都有樓梯：右端樓梯點、左端直接連第一個走廊點
                g.add_edge(f"{name}_{f - 1}_s", s, rng.randint(20, 40))
                g.add_edge(f"{name}_{f - 1}_h0", f"{name}_{f}_h0", rng.randint(20, 40))
        if b > 0:
            a0, b0 = f"B{b - 1}_1_s", f"{name}_1_h0"
            g.add_edge(a0, b0, walk(a0, b0))
    return g


def make_matrix(k, seed=0):
    """隨機平面上 k + 2 個點的直線距離表（0 = S，k + 1 = T），滿足三角不等式。

    時間複雜度：O(k²)
    空間複雜度：O(k²)
    """
    rng = random.Random(seed)
    pts = [(rng.uniform(0, 100), rng.uniform(0, 100)) for _ in range(k + 2)]
    return [[math.hypot(a[0] - b[0], a[1] - b[1]) for b in pts] for a in pts]
