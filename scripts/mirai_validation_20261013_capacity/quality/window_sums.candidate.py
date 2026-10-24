def window_sums(numbers, k):
    if isinstance(k, bool) or not isinstance(k, int):
        raise ValueError("k must be a positive integer")
    if k <= 0:
        raise ValueError("k must be a positive integer")

    n = len(numbers)
    if k > n:
        return []

    result = []
    current_sum = sum(numbers[:k])
    result.append(current_sum)

    for i in range(k, n):
        current_sum += numbers[i] - numbers[i - k]
        result.append(current_sum)

    return result