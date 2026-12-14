"""排序與搜尋：merge sort（沿用自塔防專題）、lower_bound 迴圈版與遞迴版、線性對照組。"""


def merge_sort(items, key=None, reverse=False):
    """穩定的 merge sort，回傳新 list，不改動輸入。

    reverse=True 時同 key 的元素仍維持原本先後。
    時間複雜度：O(n log n)（最好、平均、最差皆同）
    空間複雜度：O(n)（輔助 list 與遞迴堆疊 O(log n)）
    """
    kf = key if key is not None else (lambda x: x)
    pairs = [(kf(x), x) for x in items]

    # 「a 必須排在 b 前面」才取右邊；相等時取左邊，這樣才穩定。
    if reverse:
        right_first = lambda a, b: b[0] > a[0]
    else:
        right_first = lambda a, b: b[0] < a[0]

    def sort(lst):
        if len(lst) <= 1:
            return lst
        mid = len(lst) // 2
        left, right = sort(lst[:mid]), sort(lst[mid:])
        out = []
        i = j = 0
        while i < len(left) and j < len(right):
            if right_first(left[i], right[j]):
                out.append(right[j])
                j += 1
            else:
                out.append(left[i])
                i += 1
        out.extend(left[i:])
        out.extend(right[j:])
        return out

    return [p[1] for p in sort(pairs)]


def lower_bound(seq, target, key):
    """迴圈版 binary search：回傳第一個 key(seq[i]) >= target 的位置，都比較小時回傳 len(seq)。

    seq 必須依 key 由小到大排好。
    時間複雜度：O(log n)
    空間複雜度：O(1)
    """
    lo, hi = 0, len(seq)
    while lo < hi:
        mid = (lo + hi) // 2
        if key(seq[mid]) < target:
            lo = mid + 1
        else:
            hi = mid
    return lo


def lower_bound_rec(seq, target, key, lo=0, hi=None):
    """遞迴版 binary search，結果和 lower_bound 一樣。

    時間複雜度：O(log n)
    空間複雜度：O(log n)（遞迴堆疊）
    """
    if hi is None:
        hi = len(seq)
    if lo >= hi:
        return lo
    mid = (lo + hi) // 2
    if key(seq[mid]) < target:
        return lower_bound_rec(seq, target, key, mid + 1, hi)
    return lower_bound_rec(seq, target, key, lo, mid)


def linear_first(seq, target, key):
    """對照組：從頭掃，回傳第一個 key(seq[i]) >= target 的位置，沒有就回傳 len(seq)。

    時間複雜度：O(n)
    空間複雜度：O(1)
    """
    for i in range(len(seq)):
        if key(seq[i]) >= target:
            return i
    return len(seq)
