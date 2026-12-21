"""One user-facing error: the message key and the value it names.

Every command turns a CommandError into one line on the standard
error and the exit code 2.
"""


class CommandError(Exception):
    def __init__(self, key: str, detail=None):
        super().__init__(key)
        self.key = key
        self.detail = detail


def render(words: dict, exc: CommandError) -> str:
    template = words[exc.key]
    if exc.detail is not None:
        return template % exc.detail
    return template
