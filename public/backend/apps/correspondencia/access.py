"""Control de acceso — módulo Correspondencia."""
from __future__ import annotations

from django.db.models import Q, QuerySet
from rest_framework.exceptions import PermissionDenied

from apps.common.modules import require_user_module
from apps.common.roles import is_platform_superadmin, user_roles
from apps.entities.models import Entity

from .models import Correspondencia


def _is_admin(user) -> bool:
    return "admin" in user_roles(user)


def _is_secretario(user) -> bool:
    return "secretario" in user_roles(user)


def _is_contratista(user) -> bool:
    return "contratista" in user_roles(user)


def _is_ciudadano(user) -> bool:
    roles = user_roles(user)
    return "ciudadano" in roles and not ({"admin", "secretario", "contratista"} & roles)


def is_operador(user) -> bool:
    """Funcionario que opera la ventanilla (admin, secretario o contratista)."""
    return bool({"admin", "secretario", "contratista"} & user_roles(user))


def ensure_correspondencia_access(user, entity: Entity) -> None:
    if is_platform_superadmin(user):
        raise PermissionDenied("El superadministrador no opera el módulo de correspondencia.")
    if not user.entity_id or user.entity_id != entity.id:
        raise PermissionDenied("No tiene permisos para gestionar esta entidad.")
    require_user_module(
        user,
        "ventanilla_unica",
        message="El módulo Ventanilla Única no está habilitado.",
    )
    roles = user_roles(user)
    if not ({"admin", "secretario", "contratista", "ciudadano"} & roles):
        raise PermissionDenied("Sin permisos para operar la Ventanilla Única.")


def _visible_q(user) -> Q:
    """Radicados que el usuario puede ver (ventanilla, dependencia, apoyo, delegación)."""
    q = Q(assigned_to_id=user.id) | Q(distribuciones__funcionario_id=user.id) | Q(created_by_id=user.id)
    if _is_secretario(user) and user.secretaria_id:
        q |= (
            Q(secretaria_id=user.secretaria_id)
            | Q(dependencias_apoyo=user.secretaria_id)
            | Q(unidad_emisora__secretaria_id=user.secretaria_id)
        )
    return q


def correspondencia_queryset(user, entity: Entity) -> QuerySet[Correspondencia]:
    qs = (
        Correspondencia.objects.filter(entity=entity)
        .select_related("secretaria", "assigned_to", "created_by", "expediente", "pqrs")
        .order_by("-fecha_radicacion", "-id")
    )
    if _is_ciudadano(user):
        # El ciudadano solo ve sus propias solicitudes (PQRS) radicadas.
        return qs.filter(pqrs__created_by_id=user.id)
    if _is_admin(user):
        return qs
    if _is_secretario(user):
        if not user.secretaria_id:
            return qs.filter(Q(created_by_id=user.id) | Q(assigned_to_id=user.id)).distinct()
        return qs.filter(_visible_q(user)).distinct()
    if _is_contratista(user):
        return qs.filter(Q(assigned_to_id=user.id) | Q(distribuciones__funcionario_id=user.id)).distinct()
    return qs.none()


def user_can_access_correspondencia(user, obj: Correspondencia) -> bool:
    if is_platform_superadmin(user):
        return False
    if not user.entity_id or obj.entity_id != user.entity_id:
        return False
    if _is_admin(user):
        return True
    return correspondencia_queryset(user, obj.entity).filter(pk=obj.pk).exists()
