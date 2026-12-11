from threading import Lock


class RoundRobinLoadBalancer:
    """Distribute requests among backend replicas."""

    def __init__(self, urls):
        if not urls:
            raise ValueError("At least one replica is required")

        self.urls = list(urls)
        self.current_index = 0
        self.lock = Lock()

    def next_url(self):
        """Return the next replica URL in Round Robin order."""
        with self.lock:
            url = self.urls[self.current_index]
            self.current_index = (
                self.current_index + 1
            ) % len(self.urls)
            return url