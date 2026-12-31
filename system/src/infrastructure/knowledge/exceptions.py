class KnowledgeIngestionError(Exception):
    """Raised for known failures while ingesting documents (ADR-030).

    Messages carry a sanitized reason and, at most, the escaped path relative to
    the configured root. They must not carry document content or absolute paths,
    and the original exception must not be kept as cause or context.
    """
