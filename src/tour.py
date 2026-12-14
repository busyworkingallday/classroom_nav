"""多站順序（固定起點 S、終點 T 的 TSP）：距離表，以及暴力、貪婪、Held–Karp 三種方法。

距離表 M 的索引：0 = S，1..k = 中間地點，k+1 = T。
"""
import math
import time
from abc import ABC, abstractmethod

from .pathfinding import dijkstra_all

INF = math.inf


def distance_matrix(graph, points):
    """points[0] 是 S、最後一個是 T；每個點各跑一次 Dijkstra，回傳 (M, prevs)。

    prevs[i] 是從 points[i] 出發的 prev，之後每段路線直接倒推，不用再跑。
    時間複雜度：O(n (V + E) log V)（n = len(points) = k + 2）
    空間複雜度：O(n² + n V)
    """
    matrix, prevs = [], []
    for p in points:
        dist, prev = dijkstra_all(graph, p)
        matrix.append([dist.get(q, INF) for q in points])
        prevs.append(prev)
    return matrix, prevs


class TourResult:
    """排順序的結果：order（中間點索引 1..k 的走訪順序）、cost、optimal、timed_out。"""

    def __init__(self, order, cost, optimal, timed_out=False):
        """時間複雜度：O(1)；空間複雜度：O(1)"""
        self.order = order
        self.cost = cost
        self.optimal = optimal
        self.timed_out = timed_out

    def __repr__(self):
        return f"TourResult({self.order}, {self.cost}, optimal={self.optimal}, timed_out={self.timed_out})"


def tour_cost(matrix, order):
    """S → order → T 的總成本。

    時間複雜度：O(k)
    空間複雜度：O(1)
    """
    last, total = 0, 0
    for j in order:
        total += matrix[last][j]
        last = j
    return total + matrix[last][len(matrix) - 1]


class RouteOrderer(ABC):
    """排順序方法的共同介面：solve(matrix) -> TourResult。"""

    name = ""

    @abstractmethod
    def solve(self, matrix):
        """時間複雜度：見子類別；空間複雜度：見子類別"""


class BruteForce(RouteOrderer):
    """自己用遞迴產生所有排列，逐一算成本；超過 time_limit 秒就停，回傳目前最好的。"""

    name = "暴力列舉"

    def __init__(self, time_limit=5.0):
        """時間複雜度：O(1)；空間複雜度：O(1)"""
        self.time_limit = time_limit

    def solve(self, matrix):
        """時間複雜度：O(k! · k)；空間複雜度：O(k)（遞迴深度和目前排列）"""
        k = len(matrix) - 2
        deadline = time.perf_counter() + self.time_limit
        best = {"order": list(range(1, k + 1)), "cost": INF, "timed_out": False}
        used = [False] * (k + 2)
        cur = []

        def permute():
            if best["timed_out"]:
                return
            if len(cur) == k:
                c = tour_cost(matrix, cur)
                if c < best["cost"]:
                    best["order"], best["cost"] = list(cur), c
                return
            for j in range(1, k + 1):
                if not used[j]:
                    # 至少有一個完整順序之後、還有沒列舉的分支才算超時
                    if best["cost"] < INF and time.perf_counter() > deadline:
                        best["timed_out"] = True
                        return
                    used[j] = True
                    cur.append(j)
                    permute()
                    cur.pop()
                    used[j] = False

        permute()
        if best["cost"] == INF:  # 全部到不了時，仍回報一個順序
            best["cost"] = tour_cost(matrix, best["order"])
        return TourResult(best["order"], best["cost"], not best["timed_out"], best["timed_out"])


class Greedy(RouteOrderer):
    """每次去還沒去過、離現在位置最近的點；不保證最好。"""

    name = "貪婪法"

    def solve(self, matrix):
        """時間複雜度：O(k²)；空間複雜度：O(k)"""
        k = len(matrix) - 2
        visited = [False] * (k + 2)
        order, last = [], 0
        for _ in range(k):
            nxt, best = None, INF
            for j in range(1, k + 1):
                if not visited[j] and (nxt is None or matrix[last][j] < best):
                    nxt, best = j, matrix[last][j]
            visited[nxt] = True
            order.append(nxt)
            last = nxt
        return TourResult(order, tour_cost(matrix, order), False)


class HeldKarp(RouteOrderer):
    """動態規劃：dp[mask][j] = 從 S 出發、走過 mask 裡的點、最後停在 j 的最小成本。"""

    name = "Held–Karp"

    def solve(self, matrix):
        """時間複雜度：O(k² · 2ᵏ)；空間複雜度：O(k · 2ᵏ)"""
        k = len(matrix) - 2
        t = k + 1
        if k == 0:
            return TourResult([], matrix[0][t], True)
        full = (1 << k) - 1
        # 第 j 個中間點（索引 1..k）對應 bit j-1
        dp = [[INF] * (k + 1) for _ in range(full + 1)]
        parent = [[0] * (k + 1) for _ in range(full + 1)]
        for j in range(1, k + 1):
            dp[1 << (j - 1)][j] = matrix[0][j]
        for mask in range(1, full + 1):
            for j in range(1, k + 1):
                cur = dp[mask][j]
                if cur == INF or not mask & (1 << (j - 1)):
                    continue
                for n in range(1, k + 1):
                    bit = 1 << (n - 1)
                    if mask & bit:
                        continue
                    nm = mask | bit
                    if cur + matrix[j][n] < dp[nm][n]:
                        dp[nm][n] = cur + matrix[j][n]
                        parent[nm][n] = j
        last, best = 1, INF
        for j in range(1, k + 1):
            if dp[full][j] + matrix[j][t] < best:
                last, best = j, dp[full][j] + matrix[j][t]
        if best == INF:  # 全部到不了
            return TourResult(list(range(1, k + 1)), INF, True)
        order, mask = [], full
        while last:
            order.append(last)
            prev = parent[mask][last]
            mask ^= 1 << (last - 1)
            last = prev
        order.reverse()
        return TourResult(order, best, True)

