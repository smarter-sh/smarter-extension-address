"""The Address extension's tools."""

from pydantic import JsonValue
from smarter.apps.backoffice.llmtool.extension import ExtensionContext, ExtensionToolError, SmarterExtensionTool

from .models import AddressParts, CheckAddressArguments, CheckAddressResult
from .services import ServiceError, validate_address

PRECISE_GRANULARITIES = ("PREMISE", "SUB_PREMISE")
"""How precisely Google must find an address to accept it: a building, or a unit inside one."""

PART_NAMES = {
    "street_number": "street number",
    "route": "street",
    "subpremise": "unit or apartment number",
    "locality": "city",
    "postal_code": "postal code",
    "administrative_area_level_1": "state or province",
    "country": "country",
}
"""The words that a person reads for Google's common types of address parts, where its own names are cryptic."""


def postal_address_of(arguments: CheckAddressArguments) -> dict[str, JsonValue]:
    """
    Return an answer as the address that Google's api reads.

    :param arguments: The validator's arguments.
    :returns: Google's ``PostalAddress``: the address's parts, or, without them, the person's words as one line.
    """
    parts = arguments.value
    if not isinstance(parts, AddressParts):
        return {"addressLines": [arguments.answer]}
    lines = [parts.line1]
    if parts.line2:
        lines.append(parts.line2)
    postal_address: dict[str, JsonValue] = {"addressLines": lines}
    known = {
        "regionCode": parts.country,
        "locality": parts.city,
        "administrativeArea": parts.region,
        "postalCode": parts.postal_code,
    }
    for key, part in known.items():
        if part:
            postal_address[key] = part
    return postal_address


def parts_of(postal_address: dict[str, JsonValue]) -> AddressParts:
    """
    Return the address that Google standardized, as a Smarter address field's parts.

    :param postal_address: Google's ``PostalAddress``.
    :returns: The parts: the first address line, then the rest joined on one line, the city, region, postal code and
        country.
    """
    lines = postal_address.get("addressLines")
    if not isinstance(lines, list):
        lines = []
    texts = [str(line) for line in lines]
    line1 = ""
    if texts:
        line1 = texts[0]
    line2 = ", ".join(texts[1:])
    parts = AddressParts(
        line1=line1,
        line2=line2,
        city=str(postal_address.get("locality") or ""),
        region=str(postal_address.get("administrativeArea") or ""),
        postal_code=str(postal_address.get("postalCode") or ""),
        country=str(postal_address.get("regionCode") or ""),
    )
    return parts


def names_of(part_types: JsonValue) -> str:
    """
    Return Google's types of address parts as words that a person reads.

    :param part_types: A list of Google's types, e.g. ``["street_number", "postal_code"]``.
    :returns: Their names, joined with commas, e.g. "street number, postal code".
    """
    if not isinstance(part_types, list):
        return ""
    names = []
    for part_type in part_types:
        name = PART_NAMES.get(str(part_type), str(part_type).replace("_", " "))
        names.append(name)
    return ", ".join(names)


def check_result(result: dict[str, JsonValue]) -> CheckAddressResult:
    """
    Return what Google's validation of an address means for the person's answer.

    Google's own rule for accepting an address is that it found the building, or a unit inside one, that the address
    is complete, and that it changed nothing. An address that lacks a part, or has a part that Google couldn't
    confirm, is refused with the parts' names. An address that Google corrected is offered as a suggestion, which the
    person accepts or refuses. An address that Google only completed, e.g. with its postal code, is accepted as Google
    completed it.

    :param result: The ``result`` of Google's response.
    :returns: The validator's result.
    """
    verdict = result.get("verdict")
    if not isinstance(verdict, dict):
        verdict = {}
    address = result.get("address")
    if not isinstance(address, dict):
        address = {}
    missing = names_of(address.get("missingComponentTypes"))
    if missing:
        return CheckAddressResult(status="invalid", reason=f"The address is missing its {missing}.")
    unconfirmed = names_of(address.get("unconfirmedComponentTypes"))
    if unconfirmed:
        return CheckAddressResult(status="invalid", reason=f"Google couldn't confirm its {unconfirmed}.")
    is_precise = verdict.get("validationGranularity") in PRECISE_GRANULARITIES
    if not verdict.get("addressComplete") or not is_precise:
        return CheckAddressResult(status="invalid", reason="Google couldn't find that address.")
    postal_address = address.get("postalAddress")
    if not isinstance(postal_address, dict):
        return CheckAddressResult(status="invalid", reason="Google couldn't find that address.")
    standardized = parts_of(postal_address)
    if verdict.get("hasReplacedComponents"):
        return CheckAddressResult(status="suggestions", suggestions=[standardized])
    return CheckAddressResult(status="valid", value=standardized)


# The class docstring is the tool's description for the LLM, which decides from it when to call the
# tool. Keep it to what the tool does, for the LLM, not for developers.
class CheckAddress(SmarterExtensionTool):
    """Checks that a postal address exists, and returns it as the post office writes it, or a corrected one."""

    name = "check_address"
    """The tool's name, which the LLM sees as ``ext_address_check_address``, and an Interview's validator names."""
    arguments_model = CheckAddressArguments
    """The validator's arguments, which Smarter validates and offers to the LLM as a JSON schema."""
    cache_ttl = 0
    """Results aren't cached: Google's terms limit how long its results may be kept."""

    def call(self, arguments: CheckAddressArguments, context: ExtensionContext) -> JsonValue:
        """
        Ask Google about the address, and say whether the Interview should accept it.

        :param arguments: The validator's arguments, validated.
        :param context: The call's context: the extension's settings and a logger.
        :returns: The validator's result, as JSON.
        :raises ExtensionToolError: when Google's api fails, so that Smarter asks the person to try again.
        """
        settings = context.settings
        postal_address = postal_address_of(arguments)
        try:
            result = validate_address(postal_address, settings.api_url, settings.google_maps_api_key.get_secret_value())
        except ServiceError as e:
            raise ExtensionToolError(f"Google's Address Validation api is unavailable: {e}") from e
        checked = check_result(result)
        # the address is the person's: the log names only the step and what Google found.
        context.logger.info("%s checked the answer to %s: %s", self.name, arguments.step, checked.status)
        return checked.model_dump(mode="json")
