def merge_ranges(ranges):
    """
    Merge overlapping and touching ranges.
    
    Args:
        ranges: list of (start, end) integer pairs where start <= end
        
    Returns:
        Sorted list of merged (start, end) tuples
        
    Raises:
        ValueError: if any pair has start > end
    """
    # Validate input
    for start, end in ranges:
        if start > end:
            raise ValueError(f"Invalid range: start ({start}) > end ({end})")
    
    # Handle empty input
    if not ranges:
        return []
    
    # Sort ranges by start, then by end
    sorted_ranges = sorted(ranges, key=lambda x: (x[0], x[1]))
    
    # Initialize result with the first range
    merged = [list(sorted_ranges[0])]
    
    # Iterate through the remaining ranges
    for start, end in sorted_ranges[1:]:
        last = merged[-1]
        # If current range overlaps or touches the last merged range
        if start <= last[1]:
            # Merge: extend the end if needed
            last[1] = max(last[1], end)
        else:
            # No overlap or touching, add new range
            merged.append([start, end])
    
    # Convert back to tuples
    return [tuple(r) for r in merged]