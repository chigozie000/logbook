import logging
from logging.handlers import RotatingFileHandler
from pythonjsonlogger import jsonlogger


def set_logger():
    logger= logging.getLogger()
    logger.setLevel(logging.DEBUG)

    handler=RotatingFileHandler(filename="logs/app.log",maxBytes=1024*1024*2,backupCount=5,mode="a")

    formatter= jsonlogger.JsonFormatter("%(asctime)s | %(name)s | %(func_name)s")

    handler.setFormatter(formatter)

    logger.addHandler(handler)

