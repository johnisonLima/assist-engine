import inspect

from core.domain.context import Context
from core.domain.conversation import ConversationId
from core.pipeline.context_builder import ContextBuilder


def test_context_builder_creates_context():
    assert ContextBuilder().build() == Context()


def test_context_builder_only_adds_the_given_identity():
    conversation_id = ConversationId("conversa")

    context = ContextBuilder().build(conversation_id)

    assert context == Context(conversation_id=conversation_id)
    assert context.memory_entries == ()


def test_context_builder_remains_synchronous():
    assert not inspect.iscoroutinefunction(ContextBuilder.build)
