import io
import unittest
import urllib.error
from unittest import mock

from qloto.providers import ProviderError, RandomnessProvider


class FetchJsonTests(unittest.TestCase):
    def test_http_error_surfaces_response_body(self) -> None:
        err = urllib.error.HTTPError(
            "https://qrng.anu.edu.au/API/jsonI.php?length=512",
            500,
            "Internal Server Error",
            {},
            io.BytesIO(b"The QRNG API is limited to 1 requests per minute.\n"),
        )
        with mock.patch("urllib.request.urlopen", side_effect=err):
            with self.assertRaises(ProviderError) as ctx:
                RandomnessProvider._fetch_json("https://qrng.anu.edu.au/API/jsonI.php?length=512")
        self.assertEqual(
            str(ctx.exception),
            "HTTP 500 from qrng.anu.edu.au: The QRNG API is limited to 1 requests per minute.",
        )


if __name__ == "__main__":
    unittest.main()
