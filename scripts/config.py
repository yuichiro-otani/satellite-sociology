"""Fixed manuscript observation windows, baseline dates, and analytical choices."""
from __future__ import annotations
BUFFER_RADIUS_M = 50
EPSILON = 0.001
BUFFER_RADII_M = (25, 50, 100)
EPSILONS = (0.0001, 0.001, 0.01)
CITY_CONFIG = {
    "shinagawa": {
        "label": "Shinagawa, Tokyo", "bbox": (35.58664,139.70251,35.63170,139.75783),
        "crs": "EPSG:32654", "dates": ("2025-06-17","2025-07-20","2025-07-25","2025-09-08","2025-09-25"),
        "baseline_date": "2025-09-08",
    },
    "christchurch": {
        "label": "Christchurch, New Zealand", "bbox": (-43.55246,172.58930,-43.50754,172.65126),
        "crs": "EPSG:32759", "dates": ("2025-12-08","2026-02-01","2026-02-21","2026-03-03"),
        "baseline_date": "2026-02-01",
    },
}
