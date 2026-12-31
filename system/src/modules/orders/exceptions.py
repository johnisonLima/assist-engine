class OrderRepositoryError(Exception):
    """Raised for known failures at the IOrderRepository boundary (ADR-034).

    The absence of an order is not a failure. Messages must not carry the order
    identifier, order data or storage details. The original exception may be kept
    as cause only when it does not carry order data.
    """
