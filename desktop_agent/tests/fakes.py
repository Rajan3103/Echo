from agent.models import ModelReply, ToolCall


def say(text):
    return ModelReply(text)


def use(*calls, text=""):
    """use(("open_app", {"app": "chrome"}), ...)"""
    return ModelReply(text, [ToolCall("same-id", name, arguments) for name, arguments in calls])


class FakeModel:
    """Plays back a script. Each entry is a reply, an exception, or a function of the messages."""

    def __init__(self, *script):
        self.script = list(script)
        self.requests = []

    def chat(self, system, messages, tools, timeout):
        self.requests.append({"system": system, "messages": list(messages), "tools": tools, "timeout": timeout})
        assert self.script, "the brain asked the model more often than the test expected"
        entry = self.script.pop(0)
        if callable(entry):
            entry = entry(messages)
        if isinstance(entry, BaseException):
            raise entry
        return entry
