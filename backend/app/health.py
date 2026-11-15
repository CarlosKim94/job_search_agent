class HealthService:
    """Reports whether the application can currently serve requests."""

    def is_healthy(self) -> bool:
        # The initial API has no external dependencies to probe.
        return True
