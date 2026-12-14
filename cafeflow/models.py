from dataclasses import dataclass


@dataclass(frozen=True)
class Drink:
    id: int
    name: str
    seconds: int
    price: int


@dataclass(frozen=True)
class Order:
    id: str
    drink_id: int
    drink_name: str
    unit_seconds: int
    quantity: int
    arrival: int
    priority: int

    @property
    def service(self):
        return self.unit_seconds * self.quantity


@dataclass(frozen=True)
class ScheduledOrder:
    order: Order
    start: int
    finish: int
    effective_priority: int
    batch: int

    @property
    def waiting(self):
        return self.start - self.order.arrival

    @property
    def turnaround(self):
        return self.finish - self.order.arrival


@dataclass(frozen=True)
class Segment:
    start: int
    finish: int
    order_ids: tuple


@dataclass(frozen=True)
class Simulation:
    algorithm: str
    rows: tuple
    segments: tuple

    @property
    def average_wait(self):
        return sum(r.waiting for r in self.rows) / len(self.rows) if self.rows else 0

    @property
    def average_turnaround(self):
        return sum(r.turnaround for r in self.rows) / len(self.rows) if self.rows else 0

    @property
    def max_wait(self):
        return max((r.waiting for r in self.rows), default=0)

    @property
    def finish(self):
        return max((s.finish for s in self.segments), default=0)

    @property
    def busy(self):
        return sum(s.finish - s.start for s in self.segments)
