from redis import Redis
from rq import Queue
from app.core.config import get_settings

settings = get_settings()
redis_conn = Redis.from_url(settings.redis_url)
accrual_queue = Queue('accrual-jobs', connection=redis_conn)
