"""
Address
=======

Checks postal addresses with Google's `Address Validation api
<https://developers.google.com/maps/documentation/address-validation>`__, so that an order is never shipped to an
address that doesn't exist. Its tool, ``check_address``, speaks the protocol of a Smarter Interview field's
``validator.tool``: name it in the field that asks for the address.

.. code-block:: yaml

    # the LLMClient's manifest
    spec:
      extensions:
        - address

    # a step of the Interview that the LLMClient holds
    - name: ship_to
      type: field
      format: address
      prompt: Where should we ship it?
      validator:
        tool: check_address

Google accepts an address when it finds the building, or a unit inside one, the address is complete, and Google
changed nothing in it. The tool then returns the address as Google standardized it, which Smarter saves in place of
what the person typed. An address that lacks a part, such as its street number, or has a part that Google couldn't
confirm, is refused with the parts' names, and the person answers again. An address that Google corrected, such as a
misspelled street, is offered to the person as a suggestion, which they accept by its number or refuse by answering
again.

Settings
--------

``google_maps_api_key``
    Required. A Google Maps Platform API key with the Address Validation API enabled. Google charges for its
    requests: see Google Maps Platform's pricing.

``api_url``
    Google's ``validateAddress`` url. Change it only to use another deployment of the same api.

Tools
-----

``check_address(answer, value, step, question)``
    Checks the address that the person answered, its parts in ``value``, and returns ``valid`` with the standardized
    address, ``invalid`` with a reason, or ``suggestions`` with Google's correction.
"""
