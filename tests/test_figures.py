import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pandas as pd

from streamlit_app import figures


def test_names_of_close_points_go_on_different_sides():
    points = pd.DataFrame({"vol": [.170, .171, .172, .50], "ret": [.15, .14, .14, .60]}, index=list("ABCD"))
    a, b, c, d = figures.name_positions(points)
    assert len({a, b, c}) == 3
    assert a == "top center" and d == "middle right"
