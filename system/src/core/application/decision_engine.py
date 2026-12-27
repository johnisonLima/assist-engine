from abc import ABC, abstractmethod
from collections.abc import Iterable
from dataclasses import dataclass, replace

from core.application.capability_recognizer import CapabilityRecognizer
from core.application.executor import Executor
from core.domain.context import Context
from core.domain.request import Request


@dataclass(frozen=True)
class ExecutorSelection:
    """Executor selecionado e o Context que acompanha sua execução (ADR-026)."""

    executor: Executor
    context: Context


class IDecisionEngine(ABC):
    """Contrato síncrono de seleção de Executor (ADR-026)."""

    @abstractmethod
    def select_executor(
        self, request: Request, context: Context
    ) -> ExecutorSelection:
        ...


class DecisionEngine(IDecisionEngine):
    """Seleciona o Executor conforme as intenções reconhecidas (ADR-018).

    Os Executors são recebidos por contrato e nunca executados aqui.
    """

    def __init__(
        self,
        *,
        recognizers: Iterable[CapabilityRecognizer[object]],
        capability_executor: Executor,
        ambiguous_intent_executor: Executor,
        fallback_executor: Executor,
    ) -> None:
        self._recognizers = tuple(recognizers)
        self._capability_executor = capability_executor
        self._ambiguous_intent_executor = ambiguous_intent_executor
        self._fallback_executor = fallback_executor

    def select_executor(
        self, request: Request, context: Context
    ) -> ExecutorSelection:
        # Todos são consultados: parar no primeiro ocultaria uma ambiguidade.
        recognized = [
            recognizer.recognize(request, context) for recognizer in self._recognizers
        ]
        intents = [intent for intent in recognized if intent is not None]

        if not intents:
            return ExecutorSelection(self._fallback_executor, context)

        if len(intents) > 1:
            return ExecutorSelection(self._ambiguous_intent_executor, context)

        return ExecutorSelection(
            self._capability_executor, replace(context, capability_intent=intents[0])
        )
