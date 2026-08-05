def abort_playwright_request(request) -> bool:
    """Do not download heavy assets; HTML still contains image URLs."""
    return request.resource_type in {"image", "media", "font"}
