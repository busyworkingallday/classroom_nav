"""校園地圖：adjacency list 存的無向圖、A* 用的估計值、資料檢查。"""
import math

from .structures import Queue

WALK_SPEED_MAX = 1.4  # 公尺/秒，比正常走路快，估計值才不會高估
WALK_SPEED_NORMAL = 1.2  # 公尺/秒，一般走路；只用來把秒數換成大約幾公尺給人看
_EPS = 1e-9


class CampusGraph:
    """adjacency list：dict[node_id] -> list[(鄰居, cost)]，cost 是步行秒數。座標是全校共用的公尺座標。"""

    def __init__(self):
        """建立空圖。

        時間複雜度：O(1)
        空間複雜度：O(1)
        """
        self._adj = {}
        self._info = {}
        self._edges = []
        self._fmc = None

    def add_node(self, node_id, building, floor, x, y, kind):
        """加入節點；重複的 id 丟 ValueError。

        時間複雜度：O(1)
        空間複雜度：O(1)
        """
        if node_id in self._info:
            raise ValueError(f"節點重複：{node_id}")
        if not (math.isfinite(x) and math.isfinite(y)):
            raise ValueError(f"座標要是有限的數：{node_id}")
        self._info[node_id] = (building, floor, x, y, kind)
        self._adj[node_id] = []

    def add_edge(self, a, b, cost):
        """加入無向邊；端點不存在或 cost < 0 丟 ValueError。

        時間複雜度：O(1)
        空間複雜度：O(1)
        """
        if a not in self._info or b not in self._info:
            raise ValueError(f"edge 端點不存在：{a}–{b}")
        if not 0 <= cost < math.inf:  # 這樣寫 nan 也擋得到
            raise ValueError(f"cost 要是 0 以上的有限數：{a}–{b}")
        self._adj[a].append((b, cost))
        self._adj[b].append((a, cost))
        self._edges.append((a, b, cost))
        self._fmc = None

    def has_node(self, node_id):
        """節點在不在圖裡。時間複雜度：O(1)；空間複雜度：O(1)"""
        return node_id in self._info

    def neighbors(self, node_id):
        """回傳 [(鄰居, cost)]。

        時間複雜度：O(1)（回傳內部 list，不要改它）
        空間複雜度：O(1)
        """
        return self._adj[node_id]

    def info(self, node_id):
        """回傳 (building, floor, x, y, kind)。

        時間複雜度：O(1)
        空間複雜度：O(1)
        """
        return self._info[node_id]

    def nodes(self, kind=None, building=None, floor=None):
        """依條件篩節點 id，保持加入順序。

        時間複雜度：O(V)
        空間複雜度：O(V)
        """
        return [n for n, (b, f, _, _, k) in self._info.items()
                if (kind is None or k == kind)
                and (building is None or b == building)
                and (floor is None or f == floor)]

    def edges(self):
        """回傳全部 (a, b, cost)（畫地圖用）。

        時間複雜度：O(E)
        空間複雜度：O(E)
        """
        return list(self._edges)

    def __len__(self):
        """節點數。時間複雜度：O(1)；空間複雜度：O(1)"""
        return len(self._info)

    def _flat_seconds(self, a, b):
        """兩點平面直線距離 ÷ 最快走路速度。"""
        _, _, xa, ya, _ = self._info[a]
        _, _, xb, yb, _ = self._info[b]
        return math.hypot(xa - xb, ya - yb) / WALK_SPEED_MAX

    def floor_min_cost(self):
        """從資料算「每差一層至少多花幾秒」：跨樓層 edge 的 (cost − 平面秒數) ÷ |樓層差| 取最小，下限 0。

        時間複雜度：O(E)（算過就記住，加 edge 才重算）
        空間複雜度：O(1)
        """
        if self._fmc is None:
            best = None
            for a, b, cost in self._edges:
                df = abs(self._info[a][1] - self._info[b][1])
                if df:
                    v = (cost - self._flat_seconds(a, b)) / df
                    if best is None or v < best:
                        best = v
            self._fmc = best if best is not None and best > 0 else 0.0
        return self._fmc

    def heuristic(self, a, b):
        """A* 估計值：平面直線距離 ÷ 1.4 ＋ |樓層差| × floor_min_cost，不會高估。

        時間複雜度：O(1)（floor_min_cost 已算好時）
        空間複雜度：O(1)
        """
        df = abs(self._info[a][1] - self._info[b][1])
        return self._flat_seconds(a, b) + df * self.floor_min_cost()

    def validate(self):
        """回傳問題清單，空的才算過：①每條 edge cost ≥ heuristic(兩端)；②從第一個點 BFS 每個點都走得到。

        時間複雜度：O(V + E)
        空間複雜度：O(V)
        """
        problems = []
        for a, b, cost in self._edges:
            h = self.heuristic(a, b)
            if cost + _EPS < h:
                problems.append(f"edge {a}–{b} cost {cost} 小於估計值 {h:.2f}")
        if self._info:
            start = next(iter(self._info))
            seen = {start}
            q = Queue()
            q.enqueue(start)
            while not q.is_empty():
                u = q.dequeue()
                for v, _ in self._adj[u]:
                    if v not in seen:
                        seen.add(v)
                        q.enqueue(v)
            for n in self._info:
                if n not in seen:
                    problems.append(f"走不到：{n}")
        return problems
