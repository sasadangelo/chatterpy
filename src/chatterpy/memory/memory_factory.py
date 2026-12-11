# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from chatterpy.core import MemoryConfig
from chatterpy.memory.memory import (
    BaseChatMemoryStrategy,
    BufferMemoryStrategy,
    SummaryMemoryStrategy,
    WindowMemoryStrategy,
)
from chatterpy.model_gateway.ports.chat_model import ChatModelPort


class MemoryFactory:
    """
    Factory to decide which memory strategy to use based on configuration.
    It returns an instance of a BaseChatMemoryStrategy.
    """

    @staticmethod
    def get_memory(config: MemoryConfig, chat_model: ChatModelPort) -> BaseChatMemoryStrategy:
        """
        Return the memory strategy chosen in the configuration.

        Args:
            config: The memory settings
            chat_model: The chat model, used by the summary strategy to write summaries
        """
        if config.chat_history == "buffer":
            return BufferMemoryStrategy()
        if config.chat_history == "window":
            # Default window size of 10 if not specified
            window_size: int = config.chat_history_window if config.chat_history_window is not None else 10
            return WindowMemoryStrategy(window=window_size)
        if config.chat_history == "summary":
            # The summary strategy needs a chat model to write the summaries
            return SummaryMemoryStrategy(chat_model=chat_model)

        raise ValueError(f"Unknown memory strategy type: {config.chat_history}")
