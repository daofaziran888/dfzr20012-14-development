"""外聘意见矛盾引文复核领域包。

公开入口：
    from app.services.opinion_review.service import OpinionReviewService
"""
from app.services.opinion_review.service import OpinionReviewService, opinion_review_service

__all__ = ["OpinionReviewService", "opinion_review_service"]
