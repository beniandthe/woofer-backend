from django.contrib.auth import authenticate, get_user_model, login, logout
from django.middleware.csrf import get_token
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from adoption.api.serializers.auth import AuthLoginRequestSerializer, AuthSignupRequestSerializer
from adoption.api.serializers.me import MeSerializer


User = get_user_model()


def _auth_user_payload(user):
    return {
        "user": MeSerializer(user).data,
    }


@method_decorator(csrf_exempt, name="dispatch")
class AuthSignupView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = AuthSignupRequestSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"]
        password = serializer.validated_data["password"]
        first_name = serializer.validated_data["first_name"]
        last_name = serializer.validated_data["last_name"]

        user = User.objects.create_user(
            username=email,
            email=email,
            first_name=first_name,
            last_name=last_name,
            password=password,
        )

        login(request._request, user)
        get_token(request._request)

        return Response(
            {
                **_auth_user_payload(user),
                "created": True,
            },
            status=status.HTTP_201_CREATED,
        )


@method_decorator(csrf_exempt, name="dispatch")
class AuthLoginView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = AuthLoginRequestSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"]
        password = serializer.validated_data["password"]

        user = authenticate(request=request._request, username=email, password=password)
        if user is None:
            raise serializers.ValidationError(
                {"credentials": "Email or password did not match a Woofer account."}
            )
        if not user.is_active:
            raise serializers.ValidationError({"credentials": "This account is not active right now."})

        login(request._request, user)
        get_token(request._request)

        return Response(
            {
                **_auth_user_payload(user),
                "created": False,
            },
            status=status.HTTP_200_OK,
        )


@method_decorator(csrf_exempt, name="dispatch")
class AuthLogoutView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        was_authenticated = bool(getattr(request._request, "user", None) and request._request.user.is_authenticated)
        logout(request._request)

        response = Response(
            {
                "logged_out": was_authenticated,
            },
            status=status.HTTP_200_OK,
        )
        response.delete_cookie("sessionid")
        response.delete_cookie("csrftoken")
        return response
