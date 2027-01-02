from fastapi import APIRouter, Query

from harmonize.config.logconfig import SERVER_LOG
from harmonize.defs.response import BaseResponse

router = APIRouter(prefix='/api')


@router.get('/logs')
async def recent_logs(limit: int = Query(100, ge=1, le=1000)) -> BaseResponse[list[str]]:
    lines = SERVER_LOG.recent(limit)
    return BaseResponse[list[str]](message='Server logs', status_code=200, value=lines)
