from dataclasses import dataclass

@dataclass
class ChatConfig:
    temperature: float = 0.7
    max_tokens: int = 1024
    thinking: bool | None = None  # None = default, True = On, False = Off
    show_thinking: bool = False   # display reasoning_content as it streams
    timeout: int = 120