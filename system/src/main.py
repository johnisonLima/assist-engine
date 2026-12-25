from core.application.orchestrator import Orchestrator
from core.domain.message import Message, MessageRole
from core.pipeline.context_builder import ContextBuilder
from core.pipeline.pipeline import Pipeline


def main() -> None:
    orchestrator = Orchestrator(
        context_builder=ContextBuilder(),
        pipeline=Pipeline([]),
    )

    message = Message(
        content="Olá, Assist!",
        role=MessageRole.USER,
    )

    response = orchestrator.process(message)

    print(response.content)


if __name__ == "__main__":
    main()
