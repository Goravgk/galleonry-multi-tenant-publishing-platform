from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.validators import validate_email
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction

from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer


User = get_user_model()


class UserSerializer(serializers.ModelSerializer):

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "full_name",
            "created_at",
        ]
        read_only_fields = fields


class RegisterSerializer(serializers.ModelSerializer):

    email = serializers.EmailField(
        validators=[],
        trim_whitespace=True,
    )

    password = serializers.CharField(
        write_only=True,
        min_length=8,
        trim_whitespace=False,
        style={"input_type": "password"},
    )

    password_confirm = serializers.CharField(
        write_only=True,
        required=True,
        trim_whitespace=False,
        style={"input_type": "password"},
    )

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "full_name",
            "password",
            "password_confirm",
        ]
        read_only_fields = ["id"]

    def validate(self, attrs):
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError({
                "password_confirm": "Passwords do not match."
            })

        return attrs

    def validate_email(self, value):
        email = User.objects.normalize_email(value).strip().lower()

        try:
            validate_email(email)
        except DjangoValidationError:
            raise serializers.ValidationError(
                "Enter a valid email address."
            )

        if User.objects.filter(email__iexact=email).exists():
            raise serializers.ValidationError(
                "A user with this email already exists."
            )

        return email

    def validate_full_name(self, value):
        full_name = value.strip()

        if not full_name:
            raise serializers.ValidationError(
                "Full name cannot be blank."
            )

        return full_name

    def validate_password(self, value):
        validate_password(value)
        return value

    def create(self, validated_data):
        validated_data.pop("password_confirm")

        try:
            with transaction.atomic():
                return User.objects.create_user(**validated_data)

        except IntegrityError as exc:
            if User.objects.filter(
                email__iexact=validated_data["email"]
            ).exists():
                raise serializers.ValidationError({
                    "email": "A user with this email already exists."
                }) from exc

            raise


class EmailTokenObtainPairSerializer(TokenObtainPairSerializer):

    def validate(self, attrs):
        email = attrs.get(self.username_field)

        if email:
            attrs[self.username_field] = (
                User.objects.normalize_email(email)
                .strip()
                .lower()
            )

        return super().validate(attrs)


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField(
        write_only=True,
        trim_whitespace=True,
    )
