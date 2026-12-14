"""功能入口 Navigator：F1 空教室查詢、F2 最近空教室路線、F3 多站行程。GUI 只呼叫這支。"""
import math
import time

from .pathfinding import FINDERS, dijkstra_all, nearest_target, path_from
from .sorting import merge_sort
from .tour import BruteForce, Greedy, HeldKarp, distance_matrix

INF = math.inf


class NearestResult:
    """F2 結果：room、seconds、path、expanded（三種方法各一個數字）、free_rooms（地圖標綠色用）。"""

    def __init__(self, room, seconds, path, expanded, free_rooms):
        """時間複雜度：O(1)；空間複雜度：O(1)"""
        self.room = room
        self.seconds = seconds
        self.path = path
        self.expanded = expanded
        self.free_rooms = free_rooms


class TourPlan:
    """F3 一種方法的結果：name、order（節點 id）、cost、legs（每段節點 list）、ms、optimal、timed_out。"""

    def __init__(self, name, order, cost, legs, ms, optimal, timed_out):
        """時間複雜度：O(1)；空間複雜度：O(1)"""
        self.name = name
        self.order = order
        self.cost = cost
        self.legs = legs
        self.ms = ms
        self.optimal = optimal
        self.timed_out = timed_out


class Navigator:
    """把 Campus 的資料和演算法組成三個功能。所有錯誤都丟 ValueError 或回傳 None，不會讓程式停掉。"""

    def __init__(self, campus):
        """時間複雜度：O(R)；空間複雜度：O(R)"""
        self.campus = campus
        self._room_list = list(campus.rooms.values())
        self._room_at = {r.node_id: r for r in self._room_list}

    def places(self):
        """選「我在哪」和多站地點用：[(node_id, 顯示名稱)]。全校地圖列大樓和 poi；沒有大樓點的室內圖列教室和 poi。

        時間複雜度：O(R + V)
        空間複雜度：O(R + V)
        """
        g = self.campus.graph
        blds = g.nodes(kind="building")
        out = [(n, self.label(n)) for n in blds] if blds else [(r.node_id, r.room_id) for r in self._room_list]
        return out + [(n, n) for n in g.nodes(kind="poi")]

    def label(self, node_id):
        """地圖點的顯示名稱：大樓「ED 工程四館」、教室用教室代碼。

        時間複雜度：O(1)
        空間複雜度：O(1)
        """
        if node_id in self._room_at:
            return self._room_at[node_id].room_id
        building, _, _, _, kind = self.campus.graph.info(node_id)
        b = self.campus.buildings.get(building)
        if kind == "building":
            return f"{building} {b.label}" if b and b.label != building else building
        return node_id

    def _check_node(self, node_id):
        if not self.campus.graph.has_node(node_id):
            raise ValueError(f"地圖上沒有這個地點：{node_id}")

    def free_rooms(self, day, start, length, people, origin=None, building=None, order="near"):
        """F1：符合條件的空教室 [(Room, 秒數, 空到第幾節)]。

        有 origin 時算步行秒數（沒有就是 None）。order="near" 由近到遠；order="long" 可以用最久的在前，
        一樣久的再由近到遠（先依距離排、再依可用時間排，merge sort 穩定所以第一次的順序會留下來）。
        「空到第幾節」是當天下一堂課開始的節次索引，之後都沒課就是 len(PERIODS)。
        時間複雜度：O(R log k + R log R)，有 origin 再加 O((V + E) log V)
        空間複雜度：O(R + V)
        """
        if order not in ("near", "long"):
            raise ValueError(f"不認得的排序方式：{order}")
        tt = self.campus.timetable
        free = tt.free_rooms(self._room_list, day, start, length, people, building)
        dist = None
        if origin is not None:
            self._check_node(origin)
            dist, _ = dijkstra_all(self.campus.graph, origin)
        rows = [(r, dist.get(r.node_id, INF) if dist is not None else None,
                 tt.free_until(r.room_id, day, start)) for r in free]
        if dist is not None:
            rows = merge_sort(rows, key=lambda x: x[1])
        if order == "long":
            rows = merge_sort(rows, key=lambda x: x[2], reverse=True)
        return rows

    def route(self, origin, goal, finder="A*"):
        """從 origin 走到 goal 的路線（GUI 點清單上某間教室時用），並回傳三種方法各展開幾個點。

        時間複雜度：O((V + E) log V)，DijkstraList 是 O(V²)
        空間複雜度：O(V + E)
        """
        self._check_node(origin)
        self._check_node(goal)
        if finder not in FINDERS:
            raise ValueError(f"不認得的找路方法：{finder}")
        results = {name: f.find(self.campus.graph, origin, goal) for name, f in FINDERS.items()}
        return results[finder], {name: r.expanded for name, r in results.items()}

    def nearest(self, origin, day, start, length, people, finder="A*"):
        """F2：從 origin 走過去最近的空教室和路線；沒有空教室或都走不到回傳 None。

        時間複雜度：O(R log k + (V + E) log V)，再加三種方法各找一次路（DijkstraList 是 O(V²)）
        空間複雜度：O(R + V + E)
        """
        self._check_node(origin)
        if finder not in FINDERS:
            raise ValueError(f"不認得的找路方法：{finder}")
        free = self.campus.timetable.free_rooms(self._room_list, day, start, length, people)
        targets = {r.node_id for r in free}
        g = self.campus.graph
        hit = nearest_target(g, origin, lambda u: u in targets)
        if hit is None:
            return None
        goal = hit.path[-1]
        results = {name: f.find(g, origin, goal) for name, f in FINDERS.items()}
        return NearestResult(self._room_at[goal], hit.cost, results[finder].path,
                             {name: r.expanded for name, r in results.items()}, free)

    def plan_tour(self, start, end, stops, time_limit=5.0):
        """F3：S → 2–8 個中間地點 → T 的走訪順序，三種方法各一個 TourPlan。

        時間複雜度：O(k (V + E) log V + k! · k + k² · 2ᵏ)（距離表＋暴力法，暴力法有時間上限＋Held–Karp）
        空間複雜度：O(k V + k · 2ᵏ)
        """
        self._check_node(start)
        self._check_node(end)
        mid = []
        for s in stops:
            self._check_node(s)
            if s != start and s != end and s not in mid:
                mid.append(s)
        if not 2 <= len(mid) <= 8:
            raise ValueError(f"中間地點要 2–8 個（去掉重複和起終點後有 {len(mid)} 個）")
        points = [start] + mid + [end]
        matrix, prevs = distance_matrix(self.campus.graph, points)
        plans = []
        for orderer in (BruteForce(time_limit), Greedy(), HeldKarp()):
            t0 = time.perf_counter()
            res = orderer.solve(matrix)
            ms = (time.perf_counter() - t0) * 1000
            seq = [0] + res.order + [len(points) - 1]
            legs = [path_from(prevs[a], points[a], points[b]) if matrix[a][b] < INF else []
                    for a, b in zip(seq, seq[1:])]
            plans.append(TourPlan(orderer.name, [points[j] for j in res.order], res.cost,
                                  legs, ms, res.optimal, res.timed_out))
        return plans
