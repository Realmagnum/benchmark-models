assert merge_ranges([]) == []
assert merge_ranges([(5,7),(1,3),(3,5),(12,12)]) == [(1,7),(12,12)]
assert merge_ranges([(2,8),(3,4),(2,8)]) == [(2,8)]
assert merge_ranges([(-5,-2),(-1,1)]) == [(-5,-2),(-1,1)]
source = [(8,9),(1,2)]
assert merge_ranges(source) == [(1,2),(8,9)] and source == [(8,9),(1,2)]
try:
    merge_ranges([(3,1)])
except ValueError:
    pass
else:
    raise AssertionError('reversed range must fail')
