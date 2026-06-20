import time
from typing import Optional
from fastapi import Request, HTTPException, status
import redis.asyncio as aioredis
from backend.utils.config import settings

# Global Redis connection pool for rate limiting
redis_client: Optional[aioredis.Redis] = None

def get_redis_client() -> aioredis.Redis:
    """
    Returns the global Redis client instance.
    """
    global redis_client
    if redis_client is None:
        redis_client = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
    return redis_client

async def rate_limiter(
    key_prefix: str,
    limit: int,
    window_seconds: int,
    request: Request
) -> None:
    """
    Sliding window rate limiter using Redis.
    
    Args:
        key_prefix: Identifier (e.g. user_id or IP).
        limit: Max requests allowed in window.
        window_seconds: Sliding window size in seconds.
        request: The active FastAPI Request.
    """
    # If Redis URL is not set or test client disables it, skip rate limiting
    try:
        redis = get_redis_client()
        current_time = time.time()
        key = f"rate_limit:{key_prefix}"
        
        # Clean up old request records older than current_time - window_seconds
        cutoff = current_time - window_seconds
        
        # Redis pipeline for efficiency
        async with redis.pipeline(transaction=True) as pipe:
            pipe.zremrangebyscore(key, 0, cutoff)
            pipe.zcard(key)
            pipe.zadd(key, {str(current_time): current_time})
            pipe.expire(key, window_seconds)
            _, current_count, _, _ = await pipe.execute()
            
        if current_count >= limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded. Try again later."
            )
    except (ConnectionError, aioredis.RedisError):
        # Graceful degradation: log warning and proceed if Redis is down
        pass

async def limit_authenticated_user(request: Request) -> None:
    """
    FastAPI dependency for standard API rate limit: 100 req/min.
    """
    # We can fetch the authenticated user's ID or IP.
    # Since auth happens in another dependency, we can fallback to IP if unauthenticated
    # or identify by token.
    auth_header = request.headers.get("Authorization")
    identifier = auth_header if auth_header else request.client.host
    await rate_limiter(
        key_prefix=f"auth:{identifier}",
        limit=settings.AUTHENTICATED_API_RATE_LIMIT_MIN,
        window_seconds=60,
        request=request
    )

async def limit_public_citizen_report(request: Request) -> None:
    """
    FastAPI dependency for public citizen reporting rate limit: 5 req/hour per IP.
    """
    ip = request.client.host
    await rate_limiter(
        key_prefix=f"public_citizen:{ip}",
        limit=settings.PUBLIC_API_RATE_LIMIT_HOUR,
        window_seconds=3600,
        request=request
    )
