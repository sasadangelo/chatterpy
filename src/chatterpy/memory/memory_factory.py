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
from chatterpy.protocols import LLMProtocol


class MemoryFactory:
    """
    Factory to decide which memory strategy to use based on configuration.
    It returns an instance of a BaseChatMemoryStrategy.
    """

    @staticmethod
    def get_memory(config: MemoryConfig, protocol: LLMProtocol) -> BaseChatMemoryStrategy:
        """
        Return the memory strategy chosen in the configuration.

        Args:
            config: The memory settings
            protocol: The chat model, used by the summary strategy to write summaries
        """
        if config.chat_history == "buffer":
            return BufferMemoryStrategy()
        if config.chat_history == "window":
            # Default window size of 10 if not specified
            window_size: int = config.chat_history_window if config.chat_history_window is not None else 10
            return WindowMemoryStrategy(window=window_size)
        if config.chat_history == "summary":
            # The summary strategy needs an LLM protocol to perform the summarization
            return SummaryMemoryStrategy(protocol=protocol)

        raise ValueError(f"Unknown memory strategy type: {config.chat_history}")
