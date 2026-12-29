"""Tests of the check_address tool, with Google's api mocked."""

import unittest
from unittest.mock import patch

from pydantic import SecretStr
from smarter.apps.backoffice.llmtool.extension.testing import call_tool, tool_context

from address.services import ServiceError
from address.tools import CheckAddress, names_of, parts_of

API_URL = "https://addressvalidation.googleapis.com/v1:validateAddress"
"""The ``api_url`` setting the tests call the tool with."""
CONTEXT = tool_context("address", google_maps_api_key=SecretStr("test-key"), api_url=API_URL)
"""A call's context, with test settings in place of an administrator's."""

PARTS = {
    "line1": "1600 Amphitheatre Pkwy",
    "line2": "",
    "city": "Mountain View",
    "region": "CA",
    "postal_code": "",
    "country": "US",
}
"""An address as a Smarter Interview's address field sends it: without its postal code."""

ARGUMENTS = {
    "step": "ship_to",
    "question": "Where should we ship it?",
    "answer": "1600 Amphitheatre Pkwy",
    "value": PARTS,
}
"""What Smarter sends a field's validator."""

STANDARDIZED = {
    "regionCode": "US",
    "postalCode": "94043-1351",
    "administrativeArea": "CA",
    "locality": "Mountain View",
    "addressLines": ["1600 Amphitheatre Pkwy"],
}
"""The address as Google standardizes it."""

STANDARDIZED_PARTS = {**PARTS, "postal_code": "94043-1351"}
"""The standardized address, as the field's parts."""


def google_result(missing=None, unconfirmed=None, granularity="PREMISE", complete=True, replaced=False) -> dict:
    """
    Return a ``result`` of Google's api.

    :param missing: The types of the parts that the address lacks.
    :param unconfirmed: The types of the parts that Google couldn't confirm.
    :param granularity: How precisely Google found the address.
    :param complete: Whether Google says that the address is complete.
    :param replaced: Whether Google corrected a part.
    :returns: The result.
    """
    verdict = {"validationGranularity": granularity, "addressComplete": complete, "hasInferredComponents": True}
    if replaced:
        verdict["hasReplacedComponents"] = True
    address = {"postalAddress": STANDARDIZED}
    if missing:
        address["missingComponentTypes"] = missing
    if unconfirmed:
        address["unconfirmedComponentTypes"] = unconfirmed
    return {"verdict": verdict, "address": address}


class TestCheckAddress(unittest.TestCase):
    """
    Test the check_address tool, as an Interview's validator calls it.

    ``validate_address()`` is mocked: the tests never call Google.
    """

    def check(self, result: dict, arguments: dict = ARGUMENTS) -> dict:
        """
        Call the tool, with Google's api answering a result.

        :param result: Google's result.
        :param arguments: The validator's arguments.
        :returns: The tool's result.
        """
        with patch("address.tools.validate_address", return_value=result):
            checked = call_tool(CheckAddress, arguments, CONTEXT)
        return checked

    def test_definition(self):
        """
        Test that the platform will load the tool, and offers the validator's arguments.

        :raises AssertionError: when Smarter's checks find a problem with the tool, or ``answer`` isn't
            its only required argument.
        """
        self.assertEqual(CheckAddress.problems(), [])
        self.assertEqual(CheckAddress.parameters()["required"], ["answer"])
        self.assertEqual(CheckAddress.cache_ttl, 0)

    def test_the_request(self):
        """
        Test that the tool sends Google the address's parts, and the person's words when it has none.

        :raises AssertionError: when ``validate_address()`` is called with other arguments.
        """
        with patch("address.tools.validate_address", return_value=google_result()) as validate:
            call_tool(CheckAddress, {**ARGUMENTS, "value": {**PARTS, "line2": "Building 40"}}, CONTEXT)
            call_tool(CheckAddress, {"answer": "1600 Amphitheatre Pkwy, Mountain View", "value": "text"}, CONTEXT)
        sent = {
            "addressLines": ["1600 Amphitheatre Pkwy", "Building 40"],
            "regionCode": "US",
            "locality": "Mountain View",
            "administrativeArea": "CA",
        }
        self.assertEqual(validate.call_args_list[0].args, (sent, API_URL, "test-key"))
        self.assertEqual(
            validate.call_args_list[1].args[0], {"addressLines": ["1600 Amphitheatre Pkwy, Mountain View"]}
        )

    def test_valid(self):
        """
        Test that an address that Google found and only completed is accepted, as Google standardized it.

        :raises AssertionError: when the result isn't valid with the standardized address.
        """
        self.assertEqual(
            self.check(google_result()),
            {"status": "valid", "reason": "", "value": STANDARDIZED_PARTS, "suggestions": []},
        )
        self.assertEqual(self.check(google_result(granularity="SUB_PREMISE"))["status"], "valid")

    def test_invalid(self):
        """
        Test that an address with a missing or unconfirmed part, or that Google couldn't find, is refused.

        :raises AssertionError: when a result isn't invalid with its reason.
        """
        cases = {
            "The address is missing its street number, unit or apartment number.": google_result(
                missing=["street_number", "subpremise"]
            ),
            "Google couldn't confirm its street, neighborhood.": google_result(unconfirmed=["route", "neighborhood"]),
            "Google couldn't find that address.": google_result(granularity="ROUTE"),
        }
        for reason, result in cases.items():
            with self.subTest(reason=reason):
                self.assertEqual(self.check(result)["status"], "invalid")
                self.assertEqual(self.check(result)["reason"], reason)
        self.assertEqual(self.check(google_result(complete=False))["reason"], "Google couldn't find that address.")
        self.assertEqual(self.check({})["reason"], "Google couldn't find that address.")
        without_address = google_result()
        del without_address["address"]["postalAddress"]
        self.assertEqual(self.check(without_address)["reason"], "Google couldn't find that address.")

    def test_suggestions(self):
        """
        Test that an address that Google corrected is offered to the person as a suggestion.

        :raises AssertionError: when the result isn't the correction, as a suggestion.
        """
        self.assertEqual(
            self.check(google_result(replaced=True)),
            {"status": "suggestions", "reason": "", "value": None, "suggestions": [STANDARDIZED_PARTS]},
        )

    def test_parts_and_names(self):
        """
        Test reading Google's address into a field's parts, and its types of parts into words.

        :raises AssertionError: when the parts or the names differ.
        """
        two_lines = parts_of({"addressLines": ["10 Main St", "Unit 4", "Rear"], "regionCode": "CA"})
        self.assertEqual((two_lines.line1, two_lines.line2, two_lines.country), ("10 Main St", "Unit 4, Rear", "CA"))
        self.assertEqual(parts_of({"addressLines": "not a list"}).line1, "")
        self.assertEqual(names_of("not a list"), "")

    def test_service_unavailable(self):
        """
        Test that Google's failure reaches Smarter as an error, so that the person is asked again.

        :raises AssertionError: when the result isn't the expected error.
        """
        with patch("address.tools.validate_address", side_effect=ServiceError("timed out")):
            result = call_tool(CheckAddress, ARGUMENTS, CONTEXT)
        self.assertEqual(result, {"error": "Google's Address Validation api is unavailable: timed out"})

    def test_invalid_arguments(self):
        """
        Test that a call without an answer is refused before Google is called.

        :raises AssertionError: when either call returns something other than an invalid arguments error.
        """
        self.assertIn("Invalid arguments", call_tool(CheckAddress, {})["error"])
        self.assertIn("Invalid arguments", call_tool(CheckAddress, {"answer": ""})["error"])
