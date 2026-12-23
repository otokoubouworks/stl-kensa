class KensaError(Exception):
    """The input (STL or table) cannot be read. code is language independent."""

    def __init__(self, code, **detail):
        super().__init__(code)
        self.code = code
        self.detail = detail
