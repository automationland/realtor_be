from fastapi import APIRouter
from models.nlu_schemas import NLURequest, NLUPayload
from services.processor import process_nlu

router = APIRouter(prefix="/nlu", tags=["NLU"])


@router.post("/parse", response_model=NLUPayload)
def parse_nlu(req: NLURequest):
    result = process_nlu(req.text)
    return NLUPayload(**result)
