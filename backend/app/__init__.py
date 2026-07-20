"""Application package for the Enterprise Knowledge Assistant backend."""

import os

os.environ["ANONYMIZED_TELEMETRY"] = "False"
os.environ["CHROMA_SERVER_NO_TELEMETRY"] = "True"
