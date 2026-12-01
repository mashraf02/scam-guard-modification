from apps.core.misc import client_ip

from .models import AuditLog, ModerationAction


def audit(actor, action, target=None, request=None, **meta):
    AuditLog.objects.create(
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        action=action,
        target_type=type(target).__name__.lower() if target is not None else "",
        target_id=str(getattr(target, "pk", "")) if target is not None else "",
        meta=meta,
        ip=client_ip(request) if request else "",
    )


def record(actor, target_type, target, action, from_status="", to_status="", note="", request=None):
    ModerationAction.objects.create(
        target_type=target_type, target_id=str(target.pk), action=action,
        from_status=from_status, to_status=to_status, note=note, actor=actor,
    )
    audit(actor, f"moderation.{action}", target, request, target_type=target_type,
          from_status=from_status, to_status=to_status)
