from fastapi import APIRouter

from app.api.v1.admin import analytics, audit_logs, auth, campaign_institutions, campaigns, dashboard, exports, institutions, integrations, options, questions, rules, sections, survey_templates, users, versions

router = APIRouter(prefix="/admin")
router.include_router(auth.router)
router.include_router(users.router)
router.include_router(audit_logs.router)
router.include_router(dashboard.router)
router.include_router(institutions.router)
router.include_router(integrations.router)
router.include_router(survey_templates.router)
router.include_router(sections.router)
router.include_router(questions.router)
router.include_router(options.router)
router.include_router(rules.router)
router.include_router(versions.router)
router.include_router(campaigns.router)
router.include_router(campaign_institutions.router)
router.include_router(analytics.router)
router.include_router(exports.router)
