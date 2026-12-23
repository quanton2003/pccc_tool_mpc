"""Hình học dùng chung cho vẽ và kiểm tra (không phụ thuộc AutoCAD)."""
import math

TOL = 1.0


def segs(pts):
    return list(zip(pts, pts[1:]))


def dist_seg(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = dx * dx + dy * dy
    t = 0 if n == 0 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / n))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def on_run(p, pts, tol=TOL):
    return any(dist_seg(p, a, b) <= tol for a, b in segs(pts))


def clip(a, b, r):
    """Đoạn a-b nằm trong hình chữ nhật r=(x0,y0,x1,y1) -> (t0,t1) hoặc None."""
    t0, t1 = 0.0, 1.0
    for k in (0, 1):
        d = b[k] - a[k]
        lo, hi = r[k] - a[k], r[k + 2] - a[k]
        if abs(d) < 1e-9:
            if lo >= 0 or hi <= 0:
                return None
            continue
        u, v = sorted((lo / d, hi / d))
        t0, t1 = max(t0, u), min(t1, v)
    return (t0, t1) if t1 - t0 > 1e-6 else None


def crossings(pts, rects):
    """Tâm và hướng (độ) của mỗi đoạn ống nằm trong tường."""
    out = []
    for a, b in segs(pts):
        for r in rects:
            c = clip(a, b, r)
            if c:
                t = sum(c) / 2
                out.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]),
                            math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 180))
    return out


def nodes(runs):
    """{điểm: tập hướng ống đi ra} tại mọi đỉnh của mạng ống."""
    pts = {(round(p[0]), round(p[1])) for r in runs for p in r}
    res = {}
    for p in pts:
        dirs = set()
        for r in runs:
            for a, b in segs(r):
                if dist_seg(p, a, b) > TOL:
                    continue
                for q in (a, b):
                    if math.dist(p, q) > TOL:
                        dirs.add(round(math.degrees(math.atan2(q[1] - p[1], q[0] - p[0]))) % 360)
        res[p] = dirs
    return res


def fitting(dirs):
    if len(dirs) == 3:
        return "PC_TEE"
    if len(dirs) == 2 and (max(dirs) - min(dirs)) != 180:
        return "PC_ELBOW"
    if len(dirs) > 3:
        return "CROSS"
    return None


def connected(start, runs):
    """Chỉ số các tuyến liên thông với điểm start (nối tại đầu mút hoặc đỉnh)."""
    seen = {i for i, r in enumerate(runs) if on_run(start, r)}
    todo = list(seen)
    while todo:
        i = todo.pop()
        for j, r in enumerate(runs):
            if j not in seen and (any(on_run(p, r) for p in runs[i])
                                  or any(on_run(p, runs[i]) for p in r)):
                seen.add(j)
                todo.append(j)
    return seen


def hit(a, b, gap=0):
    return a[0] < b[2] + gap and b[0] < a[2] + gap and a[1] < b[3] + gap and b[1] < a[3] + gap


def grid(room, max_area, max_sp=None, max_wall=None):
    """Lưới ít thiết bị nhất thỏa giới hạn; hòa thì chọn ô vuông nhất."""
    x0, y0, x1, y1 = room
    w, h = x1 - x0, y1 - y0
    best = None
    for nx in range(1, 30):
        for ny in range(1, 30):
            sx, sy = w / nx, h / ny
            if sx * sy / 1e6 > max_area:
                continue
            if max_sp and max(sx, sy) > max_sp or max_wall and max(sx, sy) / 2 > max_wall:
                continue
            key = (nx * ny, abs(sx - sy))
            if best is None or key < best[0]:
                best = (key, nx, ny)
    _, nx, ny = best
    return ([round(x0 + w / nx * (i + .5)) for i in range(nx)],
            [round(y0 + h / ny * (i + .5)) for i in range(ny)])
