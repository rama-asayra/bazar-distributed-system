# BEGIN TEST ENVIRONMENT ISOLATION
# Set deterministic defaults before importing application modules.
# Individual tests can still override these settings explicitly.
import os

os.environ["CACHE_ENABLED"] = "true"
# END TEST ENVIRONMENT ISOLATION
