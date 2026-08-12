"""Stable-code analytics groups for explicitly supported questionnaire templates."""

PILOT_TEMPLATE_SEED_KEY = "tvet_prime_customer_experience_2026"

ANALYTICS_GROUPS: dict[str, dict[str, dict[str, object]]] = {
    PILOT_TEMPLATE_SEED_KEY: {
        "technical": {
            "questions": ("F1", "F2", "F3"),
            "matrix_rows": {
                "F_PERFORMANCE": (
                    "F_LOGIN_RELIABILITY",
                    "F_PAGE_SPEED",
                    "F_NAVIGATION",
                    "F_UPLOAD_SPEED",
                    "F_UPLOAD_RELIABILITY",
                    "F_DOWNLOAD_RELIABILITY",
                    "F_SEARCH_FILTER",
                    "F_REPORT_SPEED",
                    "F_MOBILE_USABILITY",
                    "F_DESKTOP_USABILITY",
                    "F_BROWSER_COMPATIBILITY",
                    "F_AVAILABILITY",
                    "F_DATA_ACCURACY",
                    "F_ERROR_CLARITY",
                    "F_NOTIFICATION_RELIABILITY",
                )
            },
        },
        "support": {
            "questions": ("G1",),
            "matrix_rows": {
                "G1_SUPPORT": (
                    "G_SUPPORT_CONTACT",
                    "G_SUPPORT_RESPONSE",
                    "G_SUPPORT_PROFESSIONALISM",
                    "G_SUPPORT_FRIENDLINESS",
                    "G_SUPPORT_UNDERSTANDING",
                    "G_SUPPORT_KNOWLEDGE",
                    "G_SUPPORT_COMMUNICATION",
                    "G_SUPPORT_SOLUTION",
                    "G_SUPPORT_FOLLOWUP",
                    "G_SUPPORT_OVERALL",
                )
            },
        },
        "training": {
            "questions": ("G2", "G3"),
            "matrix_rows": {
                "G2_TRAINING": (
                    "G_TRAINING_RELEVANCE",
                    "G_TRAINING_CLARITY",
                    "G_TRAINING_KNOWLEDGE",
                    "G_TRAINING_DEMOS",
                    "G_TRAINING_QUESTIONS",
                    "G_TRAINING_CONFIDENCE",
                    "G_TRAINING_MATERIALS",
                    "G_TRAINING_FREQUENCY",
                )
            },
        },
    }
}


def group_definition(seed_key: str | None, group: str) -> dict[str, object] | None:
    return ANALYTICS_GROUPS.get(seed_key or "", {}).get(group)
