from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import UserViewSet

app_name = "users"

router = DefaultRouter()
router.register(r"", UserViewSet, basename="user")

urlpatterns = [
    # The router generates every route documented in
    # docs/contracts/USERS_CONTRACT.md.
    path("", include(router.urls)),
]
