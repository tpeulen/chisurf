import json

import numpy as np

from chisurf.plugins.burst.burst_analysis.calibration_report import _json_safe


def test_calibration_json_preserves_missing_values_as_strict_json_null():
    value = {"rates": [np.float64(1.2), np.nan, np.inf], "counts": np.int64(3)}
    encoded = json.dumps(_json_safe(value), allow_nan=False)
    assert json.loads(encoded) == {"rates": [1.2, None, None], "counts": 3}
