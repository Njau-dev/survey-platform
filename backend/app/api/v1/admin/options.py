from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin_user
from app.db.session import get_db
from app.models.admin_user import AdminUser
from app.schemas.question_option import MatrixRowUpdate, QuestionOptionUpdate
from app.schemas.survey_question import MoveRequest, RevisionRequest
from app.schemas.survey_template import TemplateResponse
from app.services.builder_service import delete_matrix_row, delete_option, move_matrix_row, move_option, update_matrix_row, update_option
from app.services.template_service import read_template
from app.services.audit_service import audit_actor


router = APIRouter(tags=["admin survey builder"], dependencies=[Depends(get_current_admin_user)])


def _response(db: Session, template_id: int, request: Request):
    return TemplateResponse(data=read_template(db, template_id), request_id=request.state.request_id)


@router.patch("/options/{option_id}", response_model=TemplateResponse)
def patch_option(option_id: int, payload: QuestionOptionUpdate, request: Request, admin: AdminUser = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    template = update_option(db, option_id, payload, actor=audit_actor(admin, request.state.request_id))
    return _response(db, template.id, request)


@router.delete("/options/{option_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_option(option_id: int, payload: RevisionRequest, request: Request, admin: AdminUser = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    delete_option(db, option_id, payload, actor=audit_actor(admin, request.state.request_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/options/{option_id}/move", response_model=TemplateResponse)
def reorder_option(option_id: int, payload: MoveRequest, request: Request, admin: AdminUser = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    template = move_option(db, option_id, payload, actor=audit_actor(admin, request.state.request_id))
    return _response(db, template.id, request)


@router.patch("/matrix-rows/{row_id}", response_model=TemplateResponse)
def patch_matrix_row(row_id: int, payload: MatrixRowUpdate, request: Request, admin: AdminUser = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    template = update_matrix_row(db, row_id, payload, actor=audit_actor(admin, request.state.request_id))
    return _response(db, template.id, request)


@router.delete("/matrix-rows/{row_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_matrix_row(row_id: int, payload: RevisionRequest, request: Request, admin: AdminUser = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    delete_matrix_row(db, row_id, payload, actor=audit_actor(admin, request.state.request_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/matrix-rows/{row_id}/move", response_model=TemplateResponse)
def reorder_matrix_row(row_id: int, payload: MoveRequest, request: Request, admin: AdminUser = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    template = move_matrix_row(db, row_id, payload, actor=audit_actor(admin, request.state.request_id))
    return _response(db, template.id, request)
