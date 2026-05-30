from concurrent.futures import ThreadPoolExecutor
from tools.logger import logger


class TaskManager:
    def __init__(self):
        self.executor = ThreadPoolExecutor(max_workers=5)

    def submit_task(self, func, *args, **kwargs):
        self.executor.submit(func, *args, **kwargs)
        logger.info(f"任务提交成功: {func.__name__}")
