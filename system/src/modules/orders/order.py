from dataclasses import dataclass


@dataclass(frozen=True)
class Order:
    """Pedido do caso de referência da fronteira de dados (ADR-034).

    `order_id` é opaco e `status` é texto livre: nenhum dos dois é normalizado
    ou interpretado.
    """

    order_id: str
    status: str

    def __post_init__(self) -> None:
        for name in ("order_id", "status"):
            value = getattr(self, name)

            if not isinstance(value, str):
                raise TypeError(f"Order {name} must be text.")

            if not value.strip():
                raise ValueError(f"Order {name} cannot be empty.")
