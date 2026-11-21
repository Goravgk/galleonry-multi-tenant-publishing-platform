import uuid
from django.conf import settings
from django.db import models


from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db.models import Q, UniqueConstraint
from django.db.models.functions import Lower


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Email address is required.")

        email = self.normalize_email(email).strip().lower()

        try:
            validate_email(email)
        except ValidationError:
            raise ValueError("Enter a valid email address.")

        full_name = (extra_fields.get("full_name") or "").strip()

        if not full_name:
            raise ValueError("Full name is required.")

        extra_fields["full_name"] = full_name

        user = self.model(email=email, **extra_fields)

        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()

        user.save(using=self._db)

        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)

        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        if not password:
            raise ValueError("Superuser must have a password.")

        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")

        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")

        return self._create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    email = models.EmailField(unique=True)

    full_name = models.CharField(max_length=150)

    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]

    class Meta:
        db_table = "accounts_user"
        ordering = ["-created_at"]

        constraints = [
            UniqueConstraint(
                Lower("email"),
                name="unique_accounts_user_lower_email",
            ),
            models.CheckConstraint(
                condition=~Q(full_name=""),
                name="accounts_user_full_name_not_empty",
            ),
        ]

    def clean(self):
        super().clean()

        if self.email:
            self.email = (
                self.__class__.objects.normalize_email(self.email)
                .strip()
                .lower()
            )

            try:
                validate_email(self.email)
            except ValidationError:
                raise ValidationError({
                    "email": "Enter a valid email address."
                })

        self.full_name = (self.full_name or "").strip()

        if not self.full_name:
            raise ValidationError({
                "full_name": "Full name cannot be blank."
            })

    def save(self, *args, **kwargs):
        if self.email:
            self.email = (
                self.__class__.objects.normalize_email(self.email)
                .strip()
                .lower()
            )

        self.full_name = (self.full_name or "").strip()

        if not self.full_name:
            raise ValueError("Full name cannot be blank.")

        super().save(*args, **kwargs)

    def __str__(self):
        return self.email



class Membership(models.Model):
    class Role(models.TextChoices):
        OWNER = "owner", "Owner"
        EDITOR = "editor", "Editor"
        AUTHOR = "author", "Author"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="memberships",
    )

    publication = models.ForeignKey(
        "tenants.Publication",
        on_delete=models.CASCADE,
        related_name="memberships",
    )

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.AUTHOR,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "accounts_membership"
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "publication"],
                name="unique_user_publication_membership",
            )
        ]
        indexes = [
            models.Index(fields=["publication", "role"]),
        ]

    def __str__(self) -> str:
        return f"User({self.user_id}) -> Publication({self.publication_id}) [{self.role}]"
