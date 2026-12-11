"""Coordinate purchases and Order replica synchronization."""

import threading

# Only one purchase or synchronization operation
# can execute at the primary at a time.
purchase_lock = threading.Lock()

# Block further purchases if replication fails.
replication_failed = False