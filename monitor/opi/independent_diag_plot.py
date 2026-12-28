"""Lossless-extrema downsampling for the independent scope (offline testable)."""


def extrema_envelope(samples, max_points=4000):
    """Keep chronological min and max per bucket; never average away a spike.

    Samples are (slot, raw_code). A max_points value of 4000 yields <=4000
    output samples (except when max_points < 2, which is rejected).
    """
    if max_points < 2:
        raise ValueError('max_points must be >= 2')
    count = len(samples)
    if count <= max_points:
        return list(samples)
    buckets = max_points // 2
    result = []
    for bucket in range(buckets):
        start = bucket * count // buckets
        stop = (bucket + 1) * count // buckets
        lo = min(range(start, stop), key=lambda i: samples[i][1])
        hi = max(range(start, stop), key=lambda i: samples[i][1])
        for index in sorted(set((lo, hi))):
            result.append(samples[index])
    return result
