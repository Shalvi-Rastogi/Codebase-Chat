import unittest
from unittest.mock import Mock, patch

import httpx2

from llm import ImageGenerationError, generate_image, is_image_request


class ImageGenerationTests(unittest.TestCase):
    def test_detects_diagram_requests(self):
        self.assertTrue(is_image_request("Create an ER diagram"))
        self.assertTrue(is_image_request("ER diagram create"))
        self.assertTrue(is_image_request("Can you help with image creation?"))
        self.assertFalse(is_image_request("How does the login function work?"))

    @patch("llm.genai_sdk.Client")
    def test_returns_generated_image_data(self, client_factory):
        image = Mock(data="aW1hZ2U=", mime_type="image/png")
        client = client_factory.return_value
        client.interactions.create.return_value.output_image = image

        with patch.dict("os.environ", {"GEMINI_API_KEY": "test-key"}):
            result = generate_image("Create an ER diagram", [])

        self.assertEqual(
            result,
            {"data": "aW1hZ2U=", "mime_type": "image/png"},
        )
        call = client.interactions.create.call_args
        self.assertEqual(call.kwargs["model"], "gemini-nano-banana-2.1")
        self.assertEqual(call.kwargs["timeout"], 180)

    @patch("llm.genai_sdk.Client")
    def test_reports_provider_timeout_as_image_generation_error(self, client_factory):
        client_factory.return_value.interactions.create.side_effect = (
            httpx2.ReadTimeout("image request timed out")
        )

        with patch.dict("os.environ", {"GEMINI_API_KEY": "test-key"}):
            with self.assertRaisesRegex(
                ImageGenerationError, "image request timed out"
            ):
                generate_image("Create an ER diagram", [])


if __name__ == "__main__":
    unittest.main()
