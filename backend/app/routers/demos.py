from fastapi import APIRouter, Response

router = APIRouter(prefix="/api", tags=["demos"])


@router.get("/echo_safe")
def echo_safe(q: str = ""):
    """Safe echo: returns JSON and does not render HTML."""
    return {"echo": q}


# @router.get("/echo_vuln")
# def echo_vuln(q: str = ""):
#     """Vulnerable echo: returns raw HTML with user input (reflected XSS) intentionally for DAST testing."""
#     content = f"<html><body>{q}</body></html>"
#     return Response(content=content, media_type="text/html")

# Make it safe:
@router.get("/echo_vuln")
def echo_vuln(q: str = ""):
    escaped = html.escape(q)
    content = f"<html><body>{escaped}</body></html>"
    return HTMLResponse(content=content)