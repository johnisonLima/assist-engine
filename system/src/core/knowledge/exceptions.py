class KnowledgeRetrievalError(Exception):
    """Raised for known operational failures at the IKnowledgeRetriever boundary.

    The absence of evidences is not a failure. Messages must not carry the query,
    document content or paths.
    """
