"""Bit-exact Python mirror of src/rng.h: xoshiro256** seeded through splitmix64.

tests/test_rng.py checks this against the C++ implementation and published reference values.
"""
_M = (1 << 64) - 1


def _rotl(x, k):
    return ((x << k) | (x >> (64 - k))) & _M


class Rng:
    def __init__(self, seed: int):
        sm = seed & _M
        self.s = []
        for _ in range(4):
            sm = (sm + 0x9E3779B97F4A7C15) & _M
            z = sm
            z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & _M
            z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & _M
            self.s.append(z ^ (z >> 31))

    def next(self) -> int:
        s = self.s
        result = (_rotl((s[1] * 5) & _M, 7) * 9) & _M
        t = (s[1] << 17) & _M
        s[2] ^= s[0]
        s[3] ^= s[1]
        s[1] ^= s[2]
        s[0] ^= s[3]
        s[2] ^= t
        s[3] = _rotl(s[3], 45)
        return result

    def below(self, n: int) -> int:
        """Uniform integer in [0, n): Lemire multiply-shift with rejection (unbiased)."""
        while True:
            m = self.next() * n
            lo = m & _M
            if lo >= n or lo >= ((1 << 64) - n) % n:
                return m >> 64

    def uniform(self) -> float:
        return (self.next() >> 11) * 2.0 ** -53
