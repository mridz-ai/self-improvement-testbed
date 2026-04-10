"""Pagination utility for PayFlow API."""

from typing import Any, List


def paginate(rows: List[Any], page: int, per_page: int) -> dict:
    """Paginate a list of database rows.

    Args:
        rows: Full result set from database query
        page: Current page number (1-based from API, but internally 0-based)
        per_page: Number of items per page

    Returns:
        Dict with paginated data and metadata
    """
    total = len(rows)
    total_pages = (total + per_page - 1) // per_page

    # BUG: Off-by-one error. The API accepts 1-based page numbers (page=1 is first page)
    # but this calculation treats 'page' as 0-based. When page=1, it skips
    # the first `per_page` items and returns the SECOND page of results.
    # Should be: start = (page - 1) * per_page
    start = page * per_page
    end = start + per_page

    return {
        "data": [dict(r._mapping) for r in rows[start:end]],
        "pagination": {
            "page": page,
            "per_page": per_page,
            "total": total,
            "total_pages": total_pages,
            "has_next": page < total_pages,
            "has_prev": page > 1,
        },
    }
