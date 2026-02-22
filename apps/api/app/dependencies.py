from typing import Optional, Any


class ApplicationDependency:
    """Base dependency injection container."""
    
    def __init__(self):
        self._dependencies = {}

    def get(self, key: str) -> Optional[Any]:
        return self._dependencies.get(key)

    def set(self, key: str, value: Any) -> None:
        self._dependencies[key] = value


# Global dependency container
deps = ApplicationDependency()
