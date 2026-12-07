# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from chatterpy.bootstrap import build_chat_services, load_app_settings, start_logging
from chatterpy.core import AppSettings, LoggerManager
from chatterpy.interfaces.streamlit.chatbot_page import ChatBotPage
from chatterpy.interfaces.streamlit.page import Page

# Load .env and the configuration file
settings: AppSettings = load_app_settings()

# Initialize logging first
start_logging(settings.log)

# Create a main logger
logger = LoggerManager.get_logger(name="main")


# Decorator to implement the Singleton design pattern.
# A singleton ensures that there is only one instance of a specific class
# and provides a global access point to this instance.
def singleton(cls):
    instances = {}

    # Function to get the singleton instance.
    def get_instance(*args, **kwargs):
        if cls not in instances:
            instances[cls] = cls(*args, **kwargs)
        return instances[cls]

    return get_instance


# This class is responsible for managing the Streamlit application
# and navigation between different pages. It initializes the initial page, handles page selection,
# and serves as the entry point for running the application.
@singleton
class ChatBotApp:
    # The constructor load all the activities in the gpx folder of the logged in user.
    def __init__(self):
        self.current_page: Page | None = None

    # Runs the TrainingApp and initializes the first page as ActivityOverviewPage.
    def run(self):
        self.select_page(ChatBotPage(services_factory=lambda: build_chat_services(settings)))

    # Selects and renders the current page based on user navigation logic.
    def select_page(self, page: Page):
        # Here you can add logic for navigating between different pages.
        # For example, if you want to show the ActivityOverviewPage as the initial page:
        self.current_page = page
        self.current_page.render()


if __name__ == "__main__":
    app: ChatBotApp = ChatBotApp()
    app.run()
