"""API endpoints for Prompt Library management."""

from __future__ import annotations

import json
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select

from app.api.dependencies import get_container
from app.api.schemas import PromptTemplateCreateSchema, PromptTemplateListSchema, PromptTemplateSchema
from app.application.container import AppContainer
from app.core.security import get_current_user, require_role
from app.infrastructure.database.models import PromptTemplateORM, UserORM

router = APIRouter(prefix="/prompts", tags=["prompts"])


@router.get("", response_model=PromptTemplateListSchema, summary="List prompt templates")
def list_prompts(
    current_user: UserORM = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
) -> PromptTemplateListSchema:
    """Retrieve all active prompt library templates."""
    with container.sqlite_session_factory() as session:
        prompts = session.scalars(select(PromptTemplateORM).where(PromptTemplateORM.is_active == True)).all()
        results = []
        for p in prompts:
            tags = json.loads(p.tags_json) if p.tags_json else []
            results.append(
                PromptTemplateSchema(
                    id=p.id,
                    title=p.title,
                    category=p.category,
                    template_text=p.template_text,
                    tags=tags,
                    version=p.version,
                    is_active=p.is_active,
                    created_at=p.created_at.isoformat(),
                )
            )
        return PromptTemplateListSchema(prompts=results)


@router.post("", response_model=PromptTemplateSchema, summary="Create a prompt template")
def create_prompt(
    req: PromptTemplateCreateSchema,
    current_user: UserORM = Depends(require_role(["Admin", "Engineer", "Operator"])),
    container: AppContainer = Depends(get_container),
) -> PromptTemplateSchema:
    """Add a new prompt template to the Prompt Library."""
    with container.sqlite_session_factory() as session:
        p_orm = PromptTemplateORM(
            title=req.title,
            category=req.category,
            template_text=req.template_text,
            tags_json=json.dumps(req.tags),
            version=1,
            is_active=True,
        )
        session.add(p_orm)
        session.commit()

        return PromptTemplateSchema(
            id=p_orm.id,
            title=p_orm.title,
            category=p_orm.category,
            template_text=p_orm.template_text,
            tags=req.tags,
            version=1,
            is_active=True,
            created_at=p_orm.created_at.isoformat(),
        )
