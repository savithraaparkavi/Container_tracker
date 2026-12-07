class CarrierError(Exception):
    status_code = 502
    code = "carrier_error"

    def __init__(self, message: str) -> None:
        super().__init__(message)


class UnsupportedCarrierError(CarrierError):
    status_code = 422
    code = "unsupported_carrier"


class CarrierAdapterNotImplementedError(CarrierError):
    status_code = 501
    code = "carrier_adapter_not_implemented"


class CarrierConfigurationError(CarrierError):
    status_code = 503
    code = "carrier_configuration_unavailable"


class CarrierNoShipmentError(CarrierError):
    status_code = 404
    code = "no_shipment_found"


class CarrierVerificationRequiredError(CarrierError):
    status_code = 503
    code = "carrier_verification_required"


class CarrierAccessRestrictedError(CarrierError):
    status_code = 503
    code = "carrier_access_restricted"


class CarrierUnavailableError(CarrierError):
    status_code = 503
    code = "carrier_unavailable"


class CarrierLayoutChangedError(CarrierError):
    status_code = 502
    code = "carrier_layout_changed"
