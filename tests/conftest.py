"""Test configuration: provide a dummy API key before server import."""

import os

os.environ.setdefault("OPENAI_API_KEY", "sk-test-dummy-key")
