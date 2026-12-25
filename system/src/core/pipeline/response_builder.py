from core.domain.response import Response
from core.domain.result import Result


class ResponseBuilder:
    def build(self, result: Result) -> Response:
        return Response(content=result.content)
