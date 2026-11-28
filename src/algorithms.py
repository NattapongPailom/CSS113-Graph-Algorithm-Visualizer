"""ส่วนประมวลผล: DFS, BFS, Dijkstra, Prim, Kruskal

ทุกฟังก์ชันรับกราฟแบบ adjacency list (adj) และคืนผลเป็นข้อมูล ไม่พิมพ์อะไรเอง
ใช้โครงสร้างข้อมูลมาตรฐานเท่านั้น: list เป็น Stack, deque เป็น Queue, heapq เป็น Priority Queue
"""
import heapq
from collections import deque

INF = float("inf")


# ---------- ตัวช่วยสำหรับ trace (ใช้เฉพาะเมื่อส่ง trace เข้ามา) ----------
# trace คือ callback รับ event (dict ใหม่ทุกครั้ง, container ทั้งหมดเป็นสำเนา)
# ไฟล์นี้ไม่ดักจับข้อผิดพลาดใด ๆ ถ้า callback โยนข้อผิดพลาดจะลอดออกไปถึงผู้เรียก
def _edge(e):
    return [e[0], e[1], e[2]]


def _edges(es):
    return [[e[0], e[1], e[2]] for e in es]


def _components(sets, n):
    """แบ่งกลุ่ม Union-Find แบบไม่แก้ state (เดินตาม parent โดยไม่ path compression)
    คืน list ของ list จุดยอดที่เรียงแล้ว เรียงกลุ่มตามจุดยอดที่เล็กสุด"""
    parent = sets.parent
    groups = {}
    for v in range(n):
        r = v
        while parent[r] != r:
            r = parent[r]
        groups.setdefault(r, []).append(v)
    return list(groups.values())


def dfs(adj, start, trace=None):
    """DFS ด้วย Stack (ไม่ใช้ recursion) คืน (ลำดับเยี่ยมชม, เส้นของต้นไม้ [(พ่อ, ลูก, w)])"""
    tracing = trace is not None
    visited = set()
    order = []
    tree_edges = []
    stack = [(start, None, 0)]

    def state():
        return {"stack": [[a, b, c] for a, b, c in stack], "visited": list(order),
                "order": list(order), "tree_edges": _edges(tree_edges)}
    if tracing:
        trace({"type": "init", "focus": {}, "state": state()})
    while stack:
        u, parent, w = stack.pop()
        if u in visited:
            if tracing:
                trace({"type": "skip", "focus": {"node": u, "parent": parent, "reason": "visited"},
                        "state": state()})
            continue
        visited.add(u)
        order.append(u)
        if parent is not None:
            tree_edges.append((parent, u, w))
        pushed = []
        # push กลับด้าน เพื่อให้เพื่อนบ้านเลขน้อยถูก pop ก่อน
        for v, weight in reversed(adj[u]):
            if v not in visited:
                stack.append((v, u, weight))
                if tracing:
                    pushed.append(v)
        if tracing:
            trace({"type": "visit",
                   "focus": {"node": u, "parent": parent,
                             "tree_edge": [parent, u, w] if parent is not None else None,
                             "pushed": pushed},
                   "state": state()})
    if tracing:
        trace({"type": "done", "focus": {}, "state": state(),
               "result": {"order": list(order), "tree_edges": _edges(tree_edges)}})
    return order, tree_edges


def bfs(adj, start, trace=None):
    """BFS ด้วย Queue คืน (ลำดับเยี่ยมชม, เส้นของต้นไม้ [(พ่อ, ลูก, w)])"""
    tracing = trace is not None
    visited = {start}
    order = [start]
    tree_edges = []
    queue = deque([start])

    def state():
        return {"queue": list(queue), "visited": list(order),
                "order": list(order), "tree_edges": _edges(tree_edges)}
    if tracing:
        trace({"type": "init", "focus": {}, "state": state()})
    while queue:
        u = queue.popleft()
        if tracing:
            trace({"type": "dequeue", "focus": {"node": u}, "state": state()})
        for v, weight in adj[u]:
            if v not in visited:
                visited.add(v)
                order.append(v)
                tree_edges.append((u, v, weight))
                queue.append(v)
                if tracing:
                    trace({"type": "discover", "focus": {"from": u, "node": v, "w": weight},
                           "state": state()})
    if tracing:
        trace({"type": "done", "focus": {}, "state": state(),
               "result": {"order": list(order), "tree_edges": _edges(tree_edges)}})
    return order, tree_edges


def dijkstra(n, adj, src, dst, trace=None):
    """เส้นทางสั้นสุดจาก src ไป dst คืน (เส้นทาง, น้ำหนักรวม) ถ้าไปไม่ถึงคืน ([], None)"""
    tracing = trace is not None
    dist = {i: INF for i in range(n)}
    parent = {i: None for i in range(n)}
    dist[src] = 0
    heap = [(0, src)]
    settled = []

    def state():
        return {"dist": [None if dist[i] == INF else dist[i] for i in range(n)],
                "parent": [parent[i] for i in range(n)],
                "heap": [[a, b] for a, b in sorted(heap)],
                "settled": list(settled)}
    if tracing:
        trace({"type": "init", "focus": {}, "state": state()})
    while heap:
        d, u = heapq.heappop(heap)
        if d > dist[u]:
            if tracing:
                trace({"type": "skip_stale", "focus": {"node": u, "d": d}, "state": state()})
            continue            # รายการเก่าที่ถูกแทนที่แล้ว (lazy deletion)
        if tracing:
            settled.append(u)
            trace({"type": "settle", "focus": {"node": u, "d": d}, "state": state()})
        if u == dst:
            if tracing:
                trace({"type": "stop", "focus": {"node": u, "reason": "reached_dst"},
                       "state": state()})
            break
        for v, w in adj[u]:
            if tracing:
                old = None if dist[v] == INF else dist[v]
                candidate = d + w
                improved = candidate < dist[v]
            if d + w < dist[v]:
                dist[v] = d + w
                parent[v] = u
                heapq.heappush(heap, (dist[v], v))
            if tracing:
                trace({"type": "relax",
                       "focus": {"from": u, "to": v, "w": w, "candidate": candidate,
                                 "old": old, "improved": improved},
                       "state": state()})
    if dist[dst] == INF:
        if tracing:
            trace({"type": "done", "focus": {}, "state": state(),
                   "result": {"path": [], "total": None}})
        return [], None
    path = []
    cur = dst
    while cur is not None:
        path.append(cur)
        cur = parent[cur]
    path.reverse()
    if tracing:
        trace({"type": "done", "focus": {}, "state": state(),
               "result": {"path": list(path), "total": dist[dst]}})
    return path, dist[dst]


def prim(n, adj, start, trace=None):
    """Prim เริ่มที่ start คืน (เส้นของ MST [(u, v, w)], น้ำหนักรวม)
    กราฟไม่เชื่อมต่อ: ได้เฉพาะส่วนที่เชื่อมกับ start (len(mst) + 1 < n)"""
    tracing = trace is not None
    in_tree = {start}
    in_order = [start]
    mst = []
    total = 0
    heap = [(w, start, v) for v, w in adj[start]]
    heapq.heapify(heap)

    def state():
        return {"in_tree": list(in_order), "heap": [[a, b, c] for a, b, c in sorted(heap)],
                "mst": _edges(mst), "total": total}
    if tracing:
        trace({"type": "init", "focus": {}, "state": state()})
    while heap and len(in_tree) < n:
        w, u, v = heapq.heappop(heap)
        if v in in_tree:
            if tracing:
                trace({"type": "skip", "focus": {"edge": [u, v, w], "reason": "both_in_tree"},
                       "state": state()})
            continue
        in_tree.add(v)
        mst.append((u, v, w))
        total += w
        if tracing:
            in_order.append(v)
        for x, wx in adj[v]:
            if x not in in_tree:
                heapq.heappush(heap, (wx, v, x))
        if tracing:
            trace({"type": "add", "focus": {"edge": [u, v, w]}, "state": state()})
    if tracing:
        complete = len(in_tree) == n
        trace({"type": "done", "focus": {}, "state": state(),
               "result": {"mst": _edges(mst), "total": total, "reached": list(in_order),
                          "unreached": [v for v in range(n) if v not in in_tree],
                          "complete": complete,
                          "stopped": "all_reached" if complete else "heap_empty"}})
    return mst, total


class DisjointSet:
    """Union-Find (path compression + union by size) ใช้ตรวจวงกลมใน Kruskal"""

    def __init__(self, n):
        self.parent = list(range(n))
        self.size = [1] * n

    def find(self, x):
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a, b):
        """รวมสองชุด คืน False ถ้าอยู่ชุดเดียวกันอยู่แล้ว (จะเกิดวงกลม)"""
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        if self.size[ra] < self.size[rb]:
            ra, rb = rb, ra
        self.parent[rb] = ra
        self.size[ra] += self.size[rb]
        return True


def kruskal(n, edges, trace=None):
    """Kruskal คืน (เส้นของ MST [(u, v, w)], น้ำหนักรวม)
    กราฟไม่เชื่อมต่อ: ได้ Minimum Spanning Forest (len(mst) < n - 1)"""
    tracing = trace is not None
    sets = DisjointSet(n)
    mst = []
    total = 0
    ordered = sorted(edges, key=lambda e: (e[2], e[0], e[1]))
    decisions = []
    ordered_out = _edges(ordered) if tracing else None

    def state():
        return {"edges": [list(e) for e in ordered_out], "decisions": list(decisions),
                "components": _components(sets, n), "mst": _edges(mst), "total": total}
    if tracing:
        trace({"type": "init", "focus": {}, "state": state()})
    for index, (u, v, w) in enumerate(ordered):
        if sets.union(u, v):
            mst.append((u, v, w))
            total += w
            if tracing:
                decisions.append("accept")
                trace({"type": "accept", "focus": {"index": index, "edge": [u, v, w]},
                       "state": state()})
            if len(mst) == n - 1:
                break
        elif tracing:
            decisions.append("reject")
            trace({"type": "reject", "focus": {"index": index, "edge": [u, v, w], "reason": "cycle"},
                   "state": state()})
    if tracing:
        trace({"type": "done", "focus": {}, "state": state(),
               "result": {"mst": _edges(mst), "total": total,
                          "unexamined": [list(e) for e in ordered_out[len(decisions):]],
                          "components": len(_components(sets, n)),
                          "is_forest": len(mst) < n - 1}})
    return mst, total
