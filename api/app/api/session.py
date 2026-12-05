from uuid import UUID

SESSION_KEY = "user_id"


def set_session(request, user_id: UUID) -> None:
    request.session[SESSION_KEY] = str(user_id)


def clear_session(request) -> None:
    request.session.pop(SESSION_KEY, None)


def session_user_id(request) -> UUID | None:
    value = request.session.get(SESSION_KEY)
    if not value:
        return None
    try:
        return UUID(str(value))
    except (ValueError, AttributeError, TypeError):
        return None
