"""业务路由汇总：专用复核路由先于通用资源路由注册，避免固定路径被动态段匹配。"""
from __future__ import annotations

from app.routers import opinion_review, resource

ROUTERS = [opinion_review, resource]
