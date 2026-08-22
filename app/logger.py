import logging
from logging.handlers import RotatingFileHandler
from pythonjsonlogger import jsonlogger


def set_logger():
    logger= logging.getLogger()
    logger.setLevel(logging.DEBUG)

    handler=RotatingFileHandler(filename="logs/app.log",maxBytes=1024*20,backupCount=5,mode="a")

    formatter= jsonlogger.JsonFormatter("%(asctime)s | %(name)s | %(funcName)s | %(levelname)s | %(message)s")

    handler.setFormatter(formatter)

    logger.addHandler(handler)

