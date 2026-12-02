from __future__ import annotations

from typing import Any

from django.db.models.signals import (
    m2m_changed,
    post_delete,
    post_save,
    pre_save,
)
from django.dispatch import receiver

from content.models import Category, Post, PostTag, Tag
from tenants.cache import (
    bump_publication_cache_on_commit,
    bump_publication_slug_cache_on_commit,
)
from tenants.models import Publication


def _invalidate_publication_cache(
    publication_id: Any,
    *,
    using: str = "default",
    publication_slug: str | None = None,
) -> None:
    """
    Schedule publication cache invalidation after transaction commit.

    The cache helper must register its callback using the same
    database alias as the transaction that triggered the signal.
    """

    if publication_id is None:
        return

    bump_publication_cache_on_commit(
        publication_id,
        using=using,
    )

    slug = publication_slug
    if slug is None:
        slug = (
            Publication.objects.using(using)
            .filter(pk=publication_id)
            .values_list("slug", flat=True)
            .first()
        )

    if slug:
        bump_publication_slug_cache_on_commit(
            slug,
            using=using,
        )


def _invalidate_publication_slug_cache(
    publication_id: Any,
    *,
    using: str = "default",
) -> None:
    if publication_id is None:
        return

    slug = (
        Publication.objects.using(using)
        .filter(pk=publication_id)
        .values_list("slug", flat=True)
        .first()
    )

    if slug:
        bump_publication_slug_cache_on_commit(
            slug,
            using=using,
        )


def _invalidate_publication_ids(
    publication_ids: set[Any],
    *,
    using: str = "default",
) -> None:
    """Schedule cache invalidation for multiple publications."""

    for publication_id in publication_ids:
        _invalidate_publication_cache(
            publication_id,
            using=using,
        )


@receiver(
    pre_save,
    sender=Publication,
    dispatch_uid="tenants.capture_previous_publication_slug",
)
def capture_previous_publication_slug(
    sender,
    instance: Publication,
    using: str = "default",
    **kwargs: Any,
) -> None:
    if instance._state.adding or not instance.pk:
        instance._previous_publication_slug = None
        return

    instance._previous_publication_slug = (
        Publication.objects.using(using)
        .filter(pk=instance.pk)
        .values_list("slug", flat=True)
        .first()
    )


@receiver(
    post_save,
    sender=Publication,
    dispatch_uid="tenants.invalidate_publication_cache_on_save",
)
@receiver(
    post_delete,
    sender=Publication,
    dispatch_uid="tenants.invalidate_publication_cache_on_delete",
)
def invalidate_publication_cache(
    sender,
    instance: Publication,
    using: str = "default",
    **kwargs: Any,
) -> None:
    """Invalidate public API cache when Publication settings change."""

    if instance.pk:
        _invalidate_publication_cache(
            instance.pk,
            using=using,
            publication_slug=instance.slug,
        )

    previous_slug = getattr(
        instance,
        "_previous_publication_slug",
        None,
    )
    if hasattr(instance, "_previous_publication_slug"):
        delattr(instance, "_previous_publication_slug")

    if previous_slug and previous_slug != instance.slug:
        bump_publication_slug_cache_on_commit(
            previous_slug,
            using=using,
        )


@receiver(
    post_save,
    sender=Post,
    dispatch_uid="tenants.invalidate_post_cache_on_save",
)
@receiver(
    post_delete,
    sender=Post,
    dispatch_uid="tenants.invalidate_post_cache_on_delete",
)
def invalidate_post_cache(
    sender,
    instance: Post,
    created: bool = False,
    using: str = "default",
    **kwargs: Any,
) -> None:
    """
    Invalidate publication cache when a Post changes.

    Also invalidates the previous publication if the Post was moved
    between publications.
    """

    previous_publication_id = getattr(
        instance,
        "_previous_publication_id",
        None,
    )
    previous_status = getattr(
        instance,
        "_previous_status",
        None,
    )

    publication_ids = set()
    current_publication_id = getattr(
        instance,
        "tenant_id",
        None,
    )

    if instance.status == Post.Status.PUBLISHED:
        publication_ids.add(current_publication_id)

    if previous_status == Post.Status.PUBLISHED:
        publication_ids.add(previous_publication_id)

    if hasattr(instance, "_previous_publication_id"):
        delattr(instance, "_previous_publication_id")
    if hasattr(instance, "_previous_status"):
        delattr(instance, "_previous_status")

    all_publication_ids = {
        current_publication_id,
        previous_publication_id,
    } - {None}
    published_publication_ids = publication_ids - {None}

    _invalidate_publication_ids(
        published_publication_ids,
        using=using,
    )
    for publication_id in all_publication_ids - published_publication_ids:
        _invalidate_publication_slug_cache(
            publication_id,
            using=using,
        )


@receiver(
    post_save,
    sender=Category,
    dispatch_uid="tenants.invalidate_category_cache_on_save",
)
@receiver(
    post_delete,
    sender=Category,
    dispatch_uid="tenants.invalidate_category_cache_on_delete",
)
def invalidate_category_cache(
    sender,
    instance: Category,
    using: str = "default",
    **kwargs: Any,
) -> None:
    """Invalidate publication cache when a Category changes."""

    _invalidate_publication_cache(
        getattr(instance, "tenant_id", None),
        using=using,
    )


@receiver(
    post_save,
    sender=Tag,
    dispatch_uid="tenants.invalidate_tag_cache_on_save",
)
@receiver(
    post_delete,
    sender=Tag,
    dispatch_uid="tenants.invalidate_tag_cache_on_delete",
)
def invalidate_tag_cache(
    sender,
    instance: Tag,
    using: str = "default",
    **kwargs: Any,
) -> None:
    """Invalidate publication cache when a Tag changes."""

    _invalidate_publication_cache(
        getattr(instance, "tenant_id", None),
        using=using,
    )


@receiver(
    post_save,
    sender=PostTag,
    dispatch_uid="tenants.invalidate_post_tag_cache_on_save",
)
@receiver(
    post_delete,
    sender=PostTag,
    dispatch_uid="tenants.invalidate_post_tag_cache_on_delete",
)
def invalidate_post_tag_cache(
    sender,
    instance: PostTag,
    using: str = "default",
    **kwargs: Any,
) -> None:
    """
    Invalidate publication cache when a PostTag association changes.
    """

    publication_id = getattr(instance, "tenant_id", None) or getattr(
        getattr(instance, "post", None),
        "tenant_id",
        None,
    )

    _invalidate_publication_cache(
        publication_id,
        using=using,
    )


@receiver(
    pre_save,
    sender=Post,
    dispatch_uid="tenants.capture_previous_post_publication",
)
def capture_previous_post_publication(
    sender,
    instance: Post,
    using: str = "default",
    **kwargs: Any,
) -> None:
    """
    Capture the previous tenant ID before an existing Post is updated.
    """

    if instance._state.adding or not instance.pk:
        instance._previous_publication_id = None
        instance._previous_status = None
        return

    previous = (
        Post.unscoped.using(using)
        .filter(pk=instance.pk)
        .values("tenant_id", "status")
        .first()
    )

    instance._previous_publication_id = (
        previous["tenant_id"] if previous is not None else None
    )
    instance._previous_status = (
        previous["status"] if previous is not None else None
    )


def _get_post_publication_ids(
    post_ids: set[Any],
    *,
    using: str = "default",
) -> set[Any]:
    if not post_ids:
        return set()

    return (
        set(
            Post.unscoped.using(using)
            .filter(pk__in=post_ids)
            .values_list(
                "tenant_id",
                flat=True,
            )
            .distinct()
        )
        - {None}
    )


@receiver(
    m2m_changed,
    sender=PostTag,
    dispatch_uid="tenants.invalidate_post_tags_m2m_cache",
)
def invalidate_post_tags_m2m_cache(
    sender,
    instance,
    action: str,
    reverse: bool,
    model,
    pk_set,
    using: str,
    **kwargs: Any,
) -> None:
    valid_actions = {
        "pre_add",
        "post_add",
        "pre_remove",
        "post_remove",
        "pre_clear",
        "post_clear",
    }

    if action not in valid_actions:
        return

    cache_attribute = "_pending_m2m_publication_ids"

    if action.startswith("pre_"):
        if reverse:
            if action == "pre_clear":
                post_ids = set(
                    Post.unscoped.using(using)
                    .filter(tags__pk=instance.pk)
                    .values_list(
                        "pk",
                        flat=True,
                    )
                )
                publication_ids = _get_post_publication_ids(
                    post_ids,
                    using=using,
                )
            else:
                post_ids = set(pk_set or ())
                publication_ids = _get_post_publication_ids(
                    post_ids,
                    using=using,
                )
        else:
            publication_id = getattr(
                instance,
                "tenant_id",
                None,
            )
            publication_ids = (
                {publication_id}
                if publication_id is not None
                else set()
            )

        pending = getattr(
            instance,
            cache_attribute,
            None,
        )
        if pending is None:
            pending = {}
            setattr(
                instance,
                cache_attribute,
                pending,
            )

        pending[action] = publication_ids
        return

    pre_action = action.replace(
        "post_",
        "pre_",
        1,
    )

    pending = getattr(
        instance,
        cache_attribute,
        {},
    )

    publication_ids = pending.pop(
        pre_action,
        set(),
    )

    if not pending and hasattr(instance, cache_attribute):
        delattr(
            instance,
            cache_attribute,
        )

    _invalidate_publication_ids(
        publication_ids,
        using=using,
    )
