"""Redis cache client."""

import redis


class RedisCache:
    """Redis cache operations."""
    
    def __init__(self, url: str):
        self.redis = redis.from_url(url)
    
    async def get(self, key: str):
        """Get from cache."""
        return self.redis.get(key)
    
    async def set(self, key: str, value: str, ttl: int = 3600):
        """Set in cache."""
        self.redis.setex(key, ttl, value)
