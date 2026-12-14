"""核心資料結構：Stack、Queue、MinHeap（全部自行實作，沿用自塔防專題）。"""


class _Node:
    """Stack 用的單向鏈結節點。"""

    __slots__ = ("item", "next")

    def __init__(self, item, next_node):
        self.item = item
        self.next = next_node


class Stack:
    """以單向鏈結節點實作的 Stack（LIFO）。"""

    def __init__(self):
        """建立空的 Stack。

        時間複雜度：O(1)
        空間複雜度：O(1)
        """
        self._top = None
        self._size = 0

    def push(self, item):
        """把 item 放到頂端。

        時間複雜度：O(1)
        空間複雜度：O(1)
        """
        self._top = _Node(item, self._top)
        self._size += 1

    def pop(self):
        """移除並回傳頂端元素；空的時候丟 IndexError。

        時間複雜度：O(1)
        空間複雜度：O(1)
        """
        if self._top is None:
            raise IndexError("pop from empty Stack")
        node = self._top
        self._top = node.next
        self._size -= 1
        return node.item

    def peek(self):
        """回傳頂端元素但不移除；空的時候丟 IndexError。

        時間複雜度：O(1)
        空間複雜度：O(1)
        """
        if self._top is None:
            raise IndexError("peek from empty Stack")
        return self._top.item

    def is_empty(self):
        """回傳是否為空。

        時間複雜度：O(1)
        空間複雜度：O(1)
        """
        return self._top is None

    def clear(self):
        """清空 Stack。

        時間複雜度：O(1)（釋放節點由垃圾回收負責）
        空間複雜度：O(1)
        """
        self._top = None
        self._size = 0

    def __len__(self):
        """回傳元素個數。

        時間複雜度：O(1)
        空間複雜度：O(1)
        """
        return self._size


class Queue:
    """以會自動擴充的環狀陣列實作的 Queue（FIFO），初始容量 8。"""

    def __init__(self):
        """建立空的 Queue，初始容量 8。

        時間複雜度：O(1)
        空間複雜度：O(1)
        """
        self._data = [None] * 8
        self._head = 0
        self._size = 0

    def _grow(self):
        """容量加倍，從 head 起依序複製（處理已繞回的情況）。

        時間複雜度：O(n)
        空間複雜度：O(n)
        """
        old = self._data
        cap = len(old)
        new = [None] * (cap * 2)
        for i in range(self._size):
            new[i] = old[(self._head + i) % cap]
        self._data = new
        self._head = 0

    def enqueue(self, item):
        """把 item 加到尾端；滿了先擴充。

        時間複雜度：攤銷 O(1)，擴充那一次為 O(n)
        空間複雜度：攤銷 O(1)
        """
        if self._size == len(self._data):
            self._grow()
        self._data[(self._head + self._size) % len(self._data)] = item
        self._size += 1

    def dequeue(self):
        """移除並回傳最前端元素；空的時候丟 IndexError。

        時間複雜度：O(1)
        空間複雜度：O(1)
        """
        if self._size == 0:
            raise IndexError("dequeue from empty Queue")
        item = self._data[self._head]
        self._data[self._head] = None
        self._head = (self._head + 1) % len(self._data)
        self._size -= 1
        return item

    def peek(self):
        """回傳最前端元素但不移除；空的時候丟 IndexError。

        時間複雜度：O(1)
        空間複雜度：O(1)
        """
        if self._size == 0:
            raise IndexError("peek from empty Queue")
        return self._data[self._head]

    def is_empty(self):
        """回傳是否為空。

        時間複雜度：O(1)
        空間複雜度：O(1)
        """
        return self._size == 0

    def __len__(self):
        """回傳元素個數。

        時間複雜度：O(1)
        空間複雜度：O(1)
        """
        return self._size


class MinHeap:
    """以陣列實作的二元 Min-Heap，存 (key, item)，只比較 key。"""

    def __init__(self, pairs=None):
        """建立 Min-Heap；給 pairs 時用 bottom-up heapify 建堆（不改動呼叫端的資料）。

        時間複雜度：O(n)（bottom-up heapify），不給 pairs 為 O(1)
        空間複雜度：O(n)（複製一份）
        """
        self._a = [(k, v) for k, v in pairs] if pairs is not None else []
        for i in range(len(self._a) // 2 - 1, -1, -1):
            self._sift_down(i)

    def _sift_up(self, i):
        """把位置 i 的元素往上調整。

        時間複雜度：O(log n)
        空間複雜度：O(1)
        """
        a = self._a
        x = a[i]
        while i > 0:
            p = (i - 1) // 2
            if x[0] < a[p][0]:
                a[i] = a[p]
                i = p
            else:
                break
        a[i] = x

    def _sift_down(self, i):
        """把位置 i 的元素往下調整。

        時間複雜度：O(log n)
        空間複雜度：O(1)
        """
        a = self._a
        n = len(a)
        x = a[i]
        while True:
            c = 2 * i + 1
            if c >= n:
                break
            if c + 1 < n and a[c + 1][0] < a[c][0]:
                c += 1
            if a[c][0] < x[0]:
                a[i] = a[c]
                i = c
            else:
                break
        a[i] = x

    def push(self, key, item):
        """加入 (key, item)。

        時間複雜度：O(log n)
        空間複雜度：O(1)（陣列攤銷擴充）
        """
        self._a.append((key, item))
        self._sift_up(len(self._a) - 1)

    def pop(self):
        """移除並回傳 key 最小的 (key, item)；空的時候丟 IndexError。

        時間複雜度：O(log n)
        空間複雜度：O(1)
        """
        a = self._a
        if not a:
            raise IndexError("pop from empty MinHeap")
        top = a[0]
        last = a.pop()
        if a:
            a[0] = last
            self._sift_down(0)
        return top

    def peek(self):
        """回傳 key 最小的 (key, item) 但不移除；空的時候丟 IndexError。

        時間複雜度：O(1)
        空間複雜度：O(1)
        """
        if not self._a:
            raise IndexError("peek from empty MinHeap")
        return self._a[0]

    def is_empty(self):
        """回傳是否為空。

        時間複雜度：O(1)
        空間複雜度：O(1)
        """
        return not self._a

    def __len__(self):
        """回傳元素個數。

        時間複雜度：O(1)
        空間複雜度：O(1)
        """
        return len(self._a)


