"""讀 data/ 的 CSV、做跨檔對照檢查、組成 Campus。全專案只有這支讀 data/。"""
import csv
import json
from pathlib import Path

from .graph import CampusGraph
from .models import PERIODS, Building, Room, Timetable

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


class DataError(Exception):
    """資料檔有錯；訊息寫哪個檔第幾列。"""


class Campus:
    """載入後的整份資料：graph、buildings（dict）、rooms（dict）、timetable。"""

    def __init__(self, graph, buildings, rooms, timetable):
        """時間複雜度：O(1)；空間複雜度：O(1)"""
        self.graph = graph
        self.buildings = buildings
        self.rooms = rooms
        self.timetable = timetable


def _rows(path):
    """讀 CSV，回傳 [(列號, dict)]，列號從 2 起算（第 1 列是標題）。"""
    if not path.exists():
        raise DataError(f"找不到 {path.name}")
    with open(path, encoding="utf-8-sig", newline="") as f:
        return [(i, row) for i, row in enumerate(csv.DictReader(f), start=2)]


def _period(code, where):
    """節次代碼換成索引；不認得丟 DataError。"""
    code = (code or "").strip()  # 欄位不夠時 DictReader 會給 None
    if code not in PERIODS:
        raise DataError(f"{where}：不認得的節次代碼 {code!r}")
    return PERIODS.index(code)


def load_campus(data_dir=DATA_DIR):
    """讀 nodes、edges、rooms、occupancy 四個 CSV，組物件、freeze、validate、跨檔對照；有錯丟 DataError。

    時間複雜度：O(V + E + R + N log k)
    空間複雜度：O(V + E + R + N)
    """
    data_dir = Path(data_dir)
    g = CampusGraph()
    for i, r in _rows(data_dir / "nodes.csv"):
        where = f"nodes.csv 第 {i} 列"
        try:
            g.add_node(r["node_id"], r["building"], int(r["floor"]),
                       float(r["x"]), float(r["y"]), r["kind"])
        except (KeyError, ValueError, TypeError) as e:
            raise DataError(f"{where}：{e}") from None
    for i, r in _rows(data_dir / "edges.csv"):
        try:
            g.add_edge(r["a"], r["b"], float(r["cost"]))
        except (KeyError, ValueError, TypeError) as e:
            raise DataError(f"edges.csv 第 {i} 列：{e}") from None
    problems = g.validate()
    if problems:
        raise DataError("地圖檢查沒過：\n" + "\n".join(problems))

    labels = {}
    if (data_dir / "buildings.csv").exists():  # 選用：中文館名
        labels = {r["code"]: r["name"] for _, r in _rows(data_dir / "buildings.csv")}
    rooms, buildings, seen_nodes = {}, {}, set()
    for i, r in _rows(data_dir / "rooms.csv"):
        where = f"rooms.csv 第 {i} 列"
        est = (r.get("capacity_estimated") or "0").strip()
        if est not in ("0", "1"):
            raise DataError(f"{where}：capacity_estimated 只能是 0 或 1，讀到 {est!r}")
        try:
            room = Room(r["room_id"], r["building"], int(r["floor"]), int(r["capacity"]),
                        r["node_id"], est == "1")
        except (KeyError, ValueError, TypeError) as e:
            raise DataError(f"{where}：{e}") from None
        if room.room_id in rooms:
            raise DataError(f"{where}：教室重複 {room.room_id}")
        if not g.has_node(room.node_id):
            raise DataError(f"{where}：node_id {room.node_id} 不在 nodes.csv")
        nb, nf, _, _, kind = g.info(room.node_id)
        if kind != "room":
            raise DataError(f"{where}：node_id {room.node_id} 的 kind 不是 room")
        if room.node_id in seen_nodes:
            raise DataError(f"{where}：node_id {room.node_id} 已經給別間教室用了")
        if (nb, nf) != (room.building, room.floor):
            raise DataError(f"{where}：大樓、樓層和 nodes.csv 的 {room.node_id} 對不上")
        seen_nodes.add(room.node_id)
        rooms[room.room_id] = room
        if room.building not in buildings:
            floors = {g.info(n)[1] for n in g.nodes(building=room.building)}
            # shortcut: floor_offset 一律 0；有坡地大樓時再在 buildings.csv 加一欄
            buildings[room.building] = Building(room.building, len(floors),
                                                label=labels.get(room.building))
        buildings[room.building].add_room(room)

    tt = Timetable()
    for i, r in _rows(data_dir / "occupancy.csv"):
        where = f"occupancy.csv 第 {i} 列"
        try:
            room_id = r["room_id"]
            day = int(r["day"])
            start = _period(r["start_period"], where)
            end = _period(r["end_period"], where)
        except (KeyError, ValueError, TypeError) as e:
            raise DataError(f"{where}：{e}") from None
        if room_id not in rooms:
            raise DataError(f"{where}：教室 {room_id} 不在 rooms.csv")
        try:
            tt.add(room_id, day, start, end)
        except ValueError as e:
            raise DataError(f"{where}：{e}") from None
    tt.freeze()
    return Campus(g, buildings, rooms, tt)


def load_schedule(path=DATA_DIR / "my_schedule.csv"):
    """E1 才用：讀自己的課表，檔案不存在回傳 None。

    時間複雜度：O(n)
    空間複雜度：O(n)
    """
    path = Path(path)
    if not path.exists():
        return None
    return [r for _, r in _rows(path)]


def load_shapes(data_dir=DATA_DIR):
    """選用：畫地圖用的大樓輪廓和道路（tools/build_data.py 產生的 map_shapes.json）；沒有這檔回傳 None。

    時間複雜度：O(形狀點數)
    空間複雜度：O(形狀點數)
    """
    path = Path(data_dir) / "map_shapes.json"
    if not path.exists():
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)
