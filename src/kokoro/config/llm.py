"""
You can find a list of available models in https://models.litellm.ai/
If you are still not sure, run the script get_model_providers.py 
to see the list of available models.

It's heavely recommended to use a fast model.
"""
import os

# MODEL = "gemini/gemini-flash-latest"
MODEL = os.getenv("KOKORO_MODEL", "gemini/gemini-2.5-flash")
