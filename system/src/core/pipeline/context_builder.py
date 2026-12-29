from core.domain.context import Context
from core.domain.conversation import ConversationId


class ContextBuilder:
    def build(self, conversation_id: ConversationId | None = None) -> Context:
        """Constrói o Context inicial somente com os dados fornecidos (ADR-022)."""
        return Context(conversation_id=conversation_id)
