import random

from .models import Order
from .storage import integer


MAX_RANDOM_ORDERS = 5000


def make_demo(store, count=120, seed=24020001):
    """Generate repeatable orders; the UI chooses a fresh seed by default."""
    count = integer(count, "Số đơn ngẫu nhiên", 1, MAX_RANDOM_ORDERS)
    seed = integer(seed, "Seed", 0, 2147483647)
    drinks = store.drinks()
    if not drinks:
        raise ValueError("Hãy thêm ít nhất một đồ uống trước khi tạo dữ liệu mẫu.")
    rng = random.Random(seed)
    orders = []
    for i in range(count):
        drink = rng.choice(drinks)
        orders.append(Order(f"CF{i+1:03}", drink.id, drink.name, drink.seconds,
                      rng.choices([1, 2, 3], [8, 3, 1])[0],
                      0 if i < 8 else rng.randint(15, 2400), rng.randint(1, 10)))
    return sorted(orders, key=lambda o: o.arrival)
