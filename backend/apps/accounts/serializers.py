from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

User = get_user_model()


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)

    class Meta:
        model = User
        fields = ["username", "email", "password", "display_name"]

    def validate_email(self, v):
        if User.objects.filter(email__iexact=v).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return v.lower()

    def validate(self, attrs):
        validate_password(attrs["password"], User(username=attrs["username"], email=attrs["email"]))
        return attrs

    def create(self, data):
        return User.objects.create_user(**data)


class MeSerializer(serializers.ModelSerializer):
    public_name = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = ["id", "username", "email", "display_name", "public_name", "bio", "avatar", "division",
                  "role", "email_verified", "email_notifications", "date_joined"]
        read_only_fields = ["id", "username", "email", "role", "email_verified", "date_joined"]


class PublicUserSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source="public_name")

    class Meta:
        model = User
        fields = ["id", "name", "avatar"]


class LoginSerializer(serializers.Serializer):
    login = serializers.CharField(help_text="Username or email")
    password = serializers.CharField()


class EmailSerializer(serializers.Serializer):
    email = serializers.EmailField()


class TokenSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()


class ResetConfirmSerializer(TokenSerializer):
    password = serializers.CharField(min_length=8)
