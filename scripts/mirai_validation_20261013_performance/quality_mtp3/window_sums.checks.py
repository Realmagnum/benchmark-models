assert window_sums([],1) == []
assert window_sums([1,2,3,4],2) == [3,5,7]
assert window_sums([-2,0,5,-3],3) == [3,2]
assert window_sums([4,7],1) == [4,7]
assert window_sums([4,7],2) == [11]
assert window_sums([4,7],3) == []
source = [1,2,3]
assert window_sums(source,2) == [3,5] and source == [1,2,3]
for invalid in [0,-1,True,1.5,'2']:
    try:
        window_sums([1,2],invalid)
    except ValueError:
        pass
    else:
        raise AssertionError('invalid k must fail')
assert window_sums(list(range(20000)),100)[:3] == [4950,5050,5150]
