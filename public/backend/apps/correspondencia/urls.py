from rest_framework.routers import DefaultRouter

from .views import ActoAdministrativoViewSet, CorrespondenciaViewSet

router = DefaultRouter()
router.register("correspondencia/actos", ActoAdministrativoViewSet, basename="correspondencia-actos")
router.register("correspondencia", CorrespondenciaViewSet, basename="correspondencia")

urlpatterns = router.urls
