class TwiggyError(Exception):
    """A business-rule refusal, e.g. "this dish contains peanut".

    `code` is a fixed machine-readable word (ALLERGEN_VIOLATION) that tests and the agent
    can rely on; `message` is a human sentence; `details` holds extra facts.
    """

    def __init__(self, code: str, message: str, **details):
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details

    def to_dict(self) -> dict:
        return {"code": self.code, "message": self.message, "details": self.details}
