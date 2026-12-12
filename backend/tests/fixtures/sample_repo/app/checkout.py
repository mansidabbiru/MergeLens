from app.orders import place_order


def checkout(cart):
    def non_empty(items):
        return [i for i in items if i]

    return place_order(non_empty(cart))
