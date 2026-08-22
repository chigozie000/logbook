
from fastapi.responses import Response
from fastapi import Request
import uuid


async def reuest_id_middleware(req:Request, call_next):
    """_summary_
    middleware function take create a request id for all request and assign it to the request, useful in logging.
    uses uuid
    Args:
        req (Request): _description_
        call_next (_type_): _description_
    """
    id=uuid.uuid4()
    req.state.request_id=str(id)
    res= await call_next(req)
    return res