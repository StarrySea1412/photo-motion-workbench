from __future__ import annotations

import base64
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from glm_relay import RelayState, _decode_image, _safe_base  # noqa: E402


class GlmRelayTests(unittest.TestCase):
    def test_allows_only_bigmodel_https_base(self):
        self.assertEqual(_safe_base("https://open.bigmodel.cn/api/paas/v4/"), "https://open.bigmodel.cn/api/paas/v4")
        with self.assertRaises(ValueError):
            _safe_base("http://open.bigmodel.cn/api/paas/v4")
        with self.assertRaises(ValueError):
            _safe_base("https://example.com/api/paas/v4")
        with self.assertRaises(ValueError):
            _safe_base("https://open.bigmodel.cn/api/paas/v4?key=leak")

    def test_rejects_non_data_url_and_large_image(self):
        with self.assertRaises(ValueError):
            _decode_image("https://example.com/image.jpg")
        huge = base64.b64encode(b"x" * (5 * 1024 * 1024 + 1)).decode()
        with self.assertRaises(ValueError):
            _decode_image("data:image/jpeg;base64," + huge)

    def test_state_requires_both_keys(self):
        state = RelayState({"GLM_API_KEY": "a", "GLM_RELAY_TOKEN": "b" * 24})
        self.assertTrue(state.ready())
        self.assertFalse(RelayState({"GLM_API_KEY": "a"}).ready())


if __name__ == "__main__":
    unittest.main()
