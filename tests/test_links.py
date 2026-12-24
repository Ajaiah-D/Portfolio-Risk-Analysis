import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from streamlit_app import links


def test_share_url_points_at_the_front_page_without_amounts():
    url = links.share_url({"AAPL": .6, "BRK.B": .4}, "https://x.streamlit.app/workbench")
    assert url == "https://x.streamlit.app/?t=AAPL%2CBRK.B&w=60.0%2C40.0"
