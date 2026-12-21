"""Tests of the call to Google's Address Validation api, with requests mocked."""

import unittest
from unittest.mock import MagicMock, patch

import requests

from address.services import TIMEOUT, ServiceError, validate_address

API_URL = "https://addressvalidation.googleapis.com/v1:validateAddress"
"""The ``api_url`` the tests call."""

ADDRESS = {"addressLines": ["1600 Amphitheatre Pkwy"], "regionCode": "US"}
"""An address, as Google reads it."""


def response(data=None, error: Exception | None = None) -> MagicMock:
    """
    Return a mocked ``requests`` response.

    :param data: What the response's ``json()`` returns.
    :param error: An exception for the response's ``raise_for_status()`` to raise, or None for a
        successful response.
    :returns: The mocked response, for ``requests.post`` to return.
    """
    mocked = MagicMock()
    mocked.json.return_value = data
    if error:
        mocked.raise_for_status.side_effect = error
    return mocked


class TestValidateAddress(unittest.TestCase):
    """
    Test ``validate_address()``, the call to Google's api.

    ``requests.post`` is mocked: the tests never call Google.
    """

    def test_result(self):
        """
        Test that the address is posted with the key in a header, and that the response's result is returned.

        :raises AssertionError: when the request or the returned result differ from what's expected.
        """
        with patch("address.services.requests.post", return_value=response({"result": {"verdict": {}}})) as post:
            self.assertEqual(validate_address(ADDRESS, API_URL, "test-key"), {"verdict": {}})
        post.assert_called_once_with(
            API_URL, json={"address": ADDRESS}, headers={"X-Goog-Api-Key": "test-key"}, timeout=TIMEOUT
        )

    def test_http_error(self):
        """
        Test that an HTTP error status, e.g. a refused API key, becomes a ``ServiceError``.

        :raises AssertionError: when no ``ServiceError`` naming the status is raised.
        """
        error = requests.HTTPError("403 Client Error: Forbidden")
        with patch("address.services.requests.post", return_value=response(error=error)):
            with self.assertRaisesRegex(ServiceError, "403"):
                validate_address(ADDRESS, API_URL, "test-key")

    def test_unreachable(self):
        """
        Test that a connection failure becomes a ``ServiceError``.

        :raises AssertionError: when no ``ServiceError`` naming the failure is raised.
        """
        with patch("address.services.requests.post", side_effect=requests.ConnectionError("refused")):
            with self.assertRaisesRegex(ServiceError, "refused"):
                validate_address(ADDRESS, API_URL, "test-key")

    def test_no_result(self):
        """
        Test that a response without a result becomes a ``ServiceError``.

        :raises AssertionError: when any of the malformed responses doesn't raise a ``ServiceError``.
        """
        for data in ({"responseId": "x"}, ["not", "a", "dict"], {"result": "not an object"}):
            with self.subTest(data=data):
                with patch("address.services.requests.post", return_value=response(data)):
                    with self.assertRaisesRegex(ServiceError, "no result"):
                        validate_address(ADDRESS, API_URL, "test-key")
