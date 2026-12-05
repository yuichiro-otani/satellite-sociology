"""Small explicit checks for repeated manuscript counts and display precision."""
from __future__ import annotations
import numpy as np
EXPECTED_BUILDING_COUNTS={"shinagawa":67402,"christchurch":28209}
EXPECTED_BVEI={"shinagawa":0.070365,"christchurch":0.216185}
EXPECTED_RING_BVEI={"shinagawa":0.070532,"christchurch":0.216821}
EXPECTED_MORAN_BVEI={"shinagawa":0.911257,"christchurch":0.925776}
EXPECTED_ZONING_DIFFERENCE={"shinagawa":0.032190,"christchurch":0.148385}


def assert_close(got,expected,precision=6):
    """Compare to manuscript's displayed decimal precision with half-unit tolerance."""
    if not np.isfinite(got) or abs(float(got)-float(expected))>0.500001*10**(-precision):
        raise AssertionError(f"Expected {expected} at {precision} decimals, got {got}")
