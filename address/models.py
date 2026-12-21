"""The arguments and result of the check_address tool, which follow Smarter's validator protocol."""

from typing import Literal, Optional, Union

from pydantic import BaseModel, Field


class AddressParts(BaseModel):
    """A postal address, sorted into the parts that a Smarter Interview's address field keeps."""

    line1: str = Field(default="", description="The street address: the number and the street, or a post office box.")
    line2: str = Field(default="", description="A flat, suite, floor or building, or empty.")
    city: str = Field(default="", description="The city, town or village.")
    region: str = Field(default="", description="The state, province, county or prefecture, or empty.")
    postal_code: str = Field(default="", description="The postal code or zip code, or empty.")
    country: str = Field(default="", description="The country, as its two-letter ISO 3166-1 alpha-2 code, e.g. CA.")


class CheckAddressArguments(BaseModel):
    """The arguments of check_address: what Smarter sends a field's validator."""

    step: str = Field(default="", description="The name of the Interview's step that asked for the address.")
    question: str = Field(default="", description="The question, as the person saw it.")
    answer: str = Field(..., min_length=1, description="What the person wrote.")
    value: Optional[Union[AddressParts, str]] = Field(
        default=None,
        description="The address, sorted into its parts, or the answer's text for a field without format: address.",
    )


class CheckAddressResult(BaseModel):
    """What check_address returns: a validator's result, as Smarter reads it."""

    status: Literal["valid", "invalid", "suggestions"] = Field(..., description="What Google found.")
    reason: str = Field(default="", description="Why the address isn't accepted, for the person to read.")
    value: Optional[AddressParts] = Field(
        default=None, description="The address as Google standardized it, which Smarter saves in place of the answer."
    )
    suggestions: list[AddressParts] = Field(
        default_factory=list, description="The address that Google corrected, for the person to accept or refuse."
    )


__all__ = ["AddressParts", "CheckAddressArguments", "CheckAddressResult"]
