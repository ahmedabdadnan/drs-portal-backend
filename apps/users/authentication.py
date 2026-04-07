from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication


class VersionedJWTAuthentication(JWTAuthentication):
    def get_user(self, validated_token):
        user = super().get_user(validated_token)
        token_version = validated_token.get("token_version")
        if token_version is None:
            raise AuthenticationFailed("token_version claim is required.")
        if int(token_version) != int(user.token_version):
            raise AuthenticationFailed("Token has been invalidated.")
        return user
