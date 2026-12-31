from abc import ABC, abstractmethod

from modules.orders.order import Order


class IOrderRepository(ABC):
    """Porta do domínio, somente leitura, para consultar pedidos (ADR-034).

    Falhas conhecidas do acesso aos dados, inclusive um registro armazenado
    inválido, são expostas como `OrderRepositoryError`; exceções inesperadas se
    propagam. Argumentos inválidos não são falhas do acesso: levantam `TypeError`
    ou `ValueError`. Texto sem representação em UTF-8 é uma falha do acesso.

    A porta não repete a operação após uma falha.
    """

    @abstractmethod
    async def find_by_id(self, order_id: str) -> Order | None:
        """Retorna o pedido com exatamente esse `order_id`.

        `None` significa que a consulta foi concluída e o pedido não existe; nunca
        indica uma falha. O identificador é comparado como recebido, sem
        normalização. Um valor não textual levanta `TypeError`; um valor vazio ou
        composto apenas por espaços, `ValueError`.
        """
        ...
