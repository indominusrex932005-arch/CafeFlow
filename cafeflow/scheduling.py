"""Deterministic, non-preemptive scheduling of one barista.

Time is simulated in integer seconds. Every dispatch considers only orders
already arrived. Input order is the FIFO tie breaker for simultaneous arrivals.
"""
from math import ceil, isfinite
from heapq import heapify, heappop, heappush, nsmallest

from .models import ScheduledOrder, Segment, Simulation

ALGORITHMS = ("FCFS", "SJF", "Priority + Aging + Batching")


def simulate(orders, algorithm="FCFS", aging_interval=120,
             batching=True, batch_factor=0.75, max_batch=4):
    orders = list(orders)
    if algorithm not in ALGORITHMS:
        raise ValueError("Thuật toán không hợp lệ.")
    if type(aging_interval) is not int or aging_interval < 1:
        raise ValueError("Chu kỳ Aging phải là số nguyên dương.")
    if not isinstance(batch_factor, (int, float)) or not isfinite(batch_factor) or not 0 < batch_factor <= 1:
        raise ValueError("Hệ số gộp phải lớn hơn 0 và không vượt quá 1.")
    if type(max_batch) is not int or not 1 <= max_batch <= 20:
        raise ValueError("Mỗi mẻ gồm 1–20 đơn.")
    seen = set()
    for o in orders:
        if not isinstance(o.id, str) or not o.id.strip() or o.id != o.id.strip() or o.id in seen:
            raise ValueError("Mã đơn phải khác nhau, không rỗng và không có khoảng trắng ở hai đầu.")
        seen.add(o.id)
        if any(type(v) is not int for v in (o.arrival, o.quantity, o.unit_seconds, o.priority)):
            raise ValueError("Thời gian, số lượng và độ ưu tiên phải là số nguyên.")
        if o.arrival < 0 or o.quantity < 1 or o.unit_seconds < 1 or not 1 <= o.priority <= 10:
            raise ValueError("Đơn không hợp lệ: thời gian đến ≥ 0, số lượng/thời gian pha > 0, ưu tiên 1–10.")
    indexed = sorted(enumerate(orders), key=lambda item: (item[1].arrival, item[0]))
    ready, rows, segments = {}, [], []
    static_queue = []
    cursor, now, batch_id = 0, 0, 0

    def effective(o):
        return max(1, o.priority - (now - o.arrival) // aging_interval)

    def key(item):
        sequence, order = item
        if algorithm == "SJF":
            return order.service, order.arrival, sequence
        if algorithm == ALGORITHMS[2]:
            return effective(order), order.arrival, sequence
        return order.arrival, sequence

    while cursor < len(indexed) or ready:
        if not ready and cursor < len(indexed):
            now = max(now, indexed[cursor][1].arrival)
        while cursor < len(indexed) and indexed[cursor][1].arrival <= now:
            sequence, order = indexed[cursor]
            ready[sequence] = order
            if algorithm != ALGORITHMS[2]:
                heappush(static_queue, (key((sequence, order)), sequence, order))
            cursor += 1
        # Aging changes keys as time advances; rebuild the priority queue at
        # each dispatch instead of retaining outdated priorities in the heap.
        if algorithm == ALGORITHMS[2]:
            queue = [(key(item), item) for item in ready.items()]
            heapify(queue)
            primary = heappop(queue)[1]
        else:
            _, sequence, order = heappop(static_queue)
            primary = (sequence, order)
        del ready[primary[0]]
        group = [primary]
        if algorithm == ALGORITHMS[2] and batching:
            # Snapshots with different service times must not share a batch.
            same = [item for item in ready.items() if
                    (item[1].drink_id, item[1].unit_seconds) ==
                    (primary[1].drink_id, primary[1].unit_seconds)]
            group += nsmallest(max_batch - 1, same, key=key)
            for item in group[1:]:
                del ready[item[0]]
        cups = sum(o.quantity for _, o in group)
        duration = sum(o.service for _, o in group)
        if algorithm == ALGORITHMS[2] and batching and cups > 1:
            duration = ceil(primary[1].unit_seconds * (1 + (cups - 1) * batch_factor))
        batch_id += 1
        end = now + duration
        segments.append(Segment(now, end, tuple(o.id for _, o in group)))
        rows.extend(ScheduledOrder(o, now, end,
                    effective(o) if algorithm == ALGORITHMS[2] else o.priority,
                    batch_id) for _, o in group)
        now = end
    return Simulation(algorithm, tuple(rows), tuple(segments))
