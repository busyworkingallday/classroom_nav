"""找路：PathFinder 抽象類別和三個子類別（Dijkstra + heap、Dijkstra + 線性找最小、A*），以及找最近目標。"""
import math
from abc import ABC, abstractmethod

from .structures import MinHeap, Stack

INF = math.inf


class PathResult:
    """找路結果：cost（到不了是 inf）、path（節點 list，到不了是 []）、expanded（真的展開的點數）。"""

    def __init__(self, cost, path, expanded):
        """時間複雜度：O(1)；空間複雜度：O(1)"""
        self.cost = cost
        self.path = path
        self.expanded = expanded

    def __repr__(self):
        return f"PathResult(cost={self.cost}, path={self.path}, expanded={self.expanded})"


def _rebuild(prev, start, goal):
    """用 Stack 從 goal 沿著 prev 倒推回 start，回傳 start→goal 的節點 list。"""
    s = Stack()
    u = goal
    while u != start:
        s.push(u)
        u = prev[u]
    s.push(start)
    path = []
    while not s.is_empty():
        path.append(s.pop())
    return path


class PathFinder(ABC):
    """找路方法的共同介面：find(graph, start, goal) -> PathResult，目標被拿出來就停。"""

    name = ""

    @abstractmethod
    def find(self, graph, start, goal):
        """回傳 start 到 goal 的最短路線。

        時間複雜度：見子類別
        空間複雜度：O(V)
        """


class DijkstraHeap(PathFinder):
    """Dijkstra，用自己寫的 MinHeap 拿最小。"""

    name = "Dijkstra(heap)"

    def find(self, graph, start, goal):
        """時間複雜度：O((V + E) log V)；空間複雜度：O(V + E)（heap 裡可能有舊紀錄）"""
        return _dijkstra_until(graph, start, lambda u: u == goal)


class DijkstraList(PathFinder):
    """Dijkstra，每次線性掃全部還沒確定的點找最小（不用 heap）。"""

    name = "Dijkstra(list)"

    def find(self, graph, start, goal):
        """時間複雜度：O(V²)；空間複雜度：O(V)"""
        dist = {start: 0}
        prev = {}
        done = set()
        expanded = 0
        while True:
            u, best = None, INF
            for v, d in dist.items():  # 線性找還沒確定、距離最小的點
                if v not in done and d < best:
                    u, best = v, d
            if u is None:
                return PathResult(INF, [], expanded)
            done.add(u)
            expanded += 1
            if u == goal:
                return PathResult(best, _rebuild(prev, start, goal), expanded)
            for v, w in graph.neighbors(u):
                if v not in done and best + w < dist.get(v, INF):
                    dist[v] = best + w
                    prev[v] = u


class AStar(PathFinder):
    """A*：heap 依 f = g + h 排，h 用 graph.heuristic（不高估）。"""

    name = "A*"

    def find(self, graph, start, goal):
        """時間複雜度：最差 O((V + E) log V)，展開點數通常比 Dijkstra 少；空間複雜度：O(V + E)"""
        dist = {start: 0}
        prev = {}
        heap = MinHeap()
        heap.push(graph.heuristic(start, goal), (0, start))
        expanded = 0
        while not heap.is_empty():
            _, (g, u) = heap.pop()
            if g > dist[u]:  # 舊紀錄：要用 g 判斷，用 f 會把每個點都跳過
                continue
            expanded += 1
            if u == goal:
                return PathResult(g, _rebuild(prev, start, goal), expanded)
            for v, w in graph.neighbors(u):
                ng = g + w
                if ng < dist.get(v, INF):
                    dist[v] = ng
                    prev[v] = u
                    heap.push(ng + graph.heuristic(v, goal), (ng, v))
        return PathResult(INF, [], expanded)


FINDERS = {f.name: f for f in (DijkstraHeap(), DijkstraList(), AStar())}


def dijkstra_all(graph, source):
    """從 source 跑完整張圖，回傳 (dist, prev)；走不到的點不在 dist 裡。

    時間複雜度：O((V + E) log V)
    空間複雜度：O(V + E)
    """
    dist = {source: 0}
    prev = {}
    done = set()
    heap = MinHeap()
    heap.push(0, source)
    while not heap.is_empty():
        c, u = heap.pop()
        if u in done:
            continue
        done.add(u)
        for v, w in graph.neighbors(u):
            if c + w < dist.get(v, INF):
                dist[v] = c + w
                prev[v] = u
                heap.push(c + w, v)
    return dist, prev


def path_from(prev, start, goal):
    """用 dijkstra_all 的 prev 倒推路線（F3 每一段用）。

    時間複雜度：O(路線長度)
    空間複雜度：O(路線長度)
    """
    return _rebuild(prev, start, goal)


def _dijkstra_until(graph, start, is_target):
    """Dijkstra + MinHeap，第一個拿出來、is_target 為真的點就停；找不到回傳 cost inf 的 PathResult。"""
    dist = {start: 0}
    prev = {}
    heap = MinHeap()
    heap.push(0, start)
    expanded = 0
    while not heap.is_empty():
        c, u = heap.pop()
        if c > dist[u]:  # 舊紀錄，不算展開
            continue
        expanded += 1
        if is_target(u):
            return PathResult(c, _rebuild(prev, start, u), expanded)
        for v, w in graph.neighbors(u):
            if c + w < dist.get(v, INF):
                dist[v] = c + w
                prev[v] = u
                heap.push(c + w, v)
    return PathResult(INF, [], expanded)


def nearest_target(graph, start, is_target):
    """Dijkstra 第一個拿出來、is_target(點) 為真的就是最近的目標；找不到回傳 None。

    時間複雜度：最差 O((V + E) log V)，目標近時提早停
    空間複雜度：O(V + E)
    """
    r = _dijkstra_until(graph, start, is_target)
    return r if r.path else None


def nearest_by_repeat(finder, graph, start, targets):
    """對照組：每個目標各跑一次 finder，取最近的；沒有走得到的回傳 None。

    時間複雜度：R × finder 的時間（R = 目標數）
    空間複雜度：O(V + E)
    """
    best = None
    for t in targets:
        r = finder.find(graph, start, t)
        if r.path and (best is None or r.cost < best.cost):
            best = r
    return best
