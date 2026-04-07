from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.documents.views import (
    CategoryViewSet,
    DocumentChunkViewSet,
    DocumentVersionViewSet,
    DocumentViewSet,
    TagViewSet,
)

router = DefaultRouter()
router.register("categories", CategoryViewSet, basename="category")
router.register("tags", TagViewSet, basename="tag")
router.register("documents", DocumentViewSet, basename="document")
router.register("document-versions", DocumentVersionViewSet, basename="document-version")
router.register("document-chunks", DocumentChunkViewSet, basename="document-chunk")

urlpatterns = [path("", include(router.urls))]
