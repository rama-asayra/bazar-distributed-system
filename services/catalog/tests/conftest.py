# BEGIN TEST ENVIRONMENT ISOLATION
# Set deterministic defaults before importing application modules.
# Individual tests can still override these settings explicitly.
import os

os.environ["SYNCHRONOUS_REPLICATION"] = "false"
os.environ["CACHE_INVALIDATION_ENABLED"] = "false"
# END TEST ENVIRONMENT ISOLATION
