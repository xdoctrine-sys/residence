import os


_COMMIT_SHA_ENV_VARS = (
    "RAILWAY_GIT_COMMIT_SHA",
    "RAILWAY_GIT_SHA",
    "HEROKU_SLUG_COMMIT",
    "RENDER_GIT_COMMIT",
    "GIT_COMMIT",
    "COMMIT_SHA",
)


def _resolve_commit_sha():
    for var in _COMMIT_SHA_ENV_VARS:
        value = os.environ.get(var)
        if value:
            value = value.strip()
            if value:
                return value
    # fallback: read static .git_commit_sha file (populated by Railway setup scripts if applicable)
    try:
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".git_commit_sha")
        if os.path.isfile(path):
            with open(path, "r", encoding="utf-8") as f:
                content = f.read().strip()
                if content:
                    return content
    except Exception:
        pass
    return "dev"


APP_COMMIT_SHA = _resolve_commit_sha()


class XAppCommitMiddleware:
    """Adds X-App-Commit response header to help verify which commit is live.

    This lets QA/debug check on Railway production that the expected commit is
    deployed without needing SSH.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        try:
            response["X-App-Commit"] = APP_COMMIT_SHA
        except Exception:
            pass
        return response


def app_commit_sha():
    return APP_COMMIT_SHA
