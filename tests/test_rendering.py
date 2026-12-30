import unittest
from pathlib import Path
from unittest.mock import patch

import landing


class LandingRenderingTests(unittest.TestCase):
    def test_trusted_landing_page_enables_its_required_javascript(self):
        with patch("landing.st.markdown"), patch("landing.st.html") as html:
            landing.render_landing()

        html.assert_called_once_with(
            landing.LANDING_HTML,
            unsafe_allow_javascript=True,
        )

    def test_landing_route_renders_without_streamlit_exceptions(self):
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(str(Path("app.py").resolve()), default_timeout=10)
        app.run()

        self.assertEqual(list(app.exception), [])


if __name__ == "__main__":
    unittest.main()
