def stable_counts(values):
    counts = {}
    order = []
    for v in values:
        if v in counts:
            counts[v] += 1
        else:
            counts[v] = 1
            order.append(v)
    return [(v, counts[v]) for v in order]