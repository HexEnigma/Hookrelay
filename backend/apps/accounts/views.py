from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import exceptions, generics, serializers, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from apps.core.exceptions import Conflict

from .serializers import (
    ChangePasswordSerializer,
    LoginSerializer,
    RegisterSerializer,
    UserSerializer,
)

User = get_user_model()
COOKIE_PATH = '/api/v1/auth/'


def _set_refresh_cookie(response, refresh):
    response.set_cookie(
        settings.REFRESH_COOKIE_NAME,
        str(refresh),
        max_age=int(settings.SIMPLE_JWT['REFRESH_TOKEN_LIFETIME'].total_seconds()),
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite='Lax',
        path=COOKIE_PATH,
    )


def _clear_refresh_cookie(response):
    response.delete_cookie(settings.REFRESH_COOKIE_NAME, path=COOKIE_PATH, samesite='Lax')


def _require_csrf_header(request):
    # Defence in depth on top of SameSite=Lax: browsers cannot add this header cross-site.
    if request.headers.get('X-Requested-With') != 'HookRelay':
        raise exceptions.PermissionDenied('Missing required header.')


def _auth_response(user, refresh, status_code):
    response = Response(
        {'user': UserSerializer(user).data, 'access': str(refresh.access_token)},
        status=status_code,
    )
    _set_refresh_cookie(response, refresh)
    return response


class AuthBaseView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'auth'


class RegisterView(AuthBaseView):
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if User.objects.filter(email__iexact=data['email']).exists():
            raise Conflict('An account with this email already exists.')
        user = User.objects.create_user(
            email=data['email'], password=data['password'], display_name=data['display_name']
        )
        return _auth_response(user, RefreshToken.for_user(user), status.HTTP_201_CREATED)


class LoginView(AuthBaseView):
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = authenticate(
            request,
            username=serializer.validated_data['email'].lower(),
            password=serializer.validated_data['password'],
        )
        if user is None or not user.is_active:
            # Same message for unknown email and wrong password: no account enumeration.
            raise exceptions.AuthenticationFailed('Invalid email or password.')
        return _auth_response(user, RefreshToken.for_user(user), status.HTTP_200_OK)


class RefreshView(AuthBaseView):
    def post(self, request):
        _require_csrf_header(request)
        token = request.COOKIES.get(settings.REFRESH_COOKIE_NAME)
        if not token:
            raise exceptions.AuthenticationFailed('Session expired. Please log in again.')
        try:
            old = RefreshToken(token)  # checks signature, expiry and the blacklist
            user = User.objects.get(id=old['user_id'], is_active=True)
            old.blacklist()  # rotation: each refresh token works exactly once
        except (TokenError, User.DoesNotExist):
            raise exceptions.AuthenticationFailed('Session expired. Please log in again.')
        new = RefreshToken.for_user(user)
        response = Response({'access': str(new.access_token)})
        _set_refresh_cookie(response, new)
        return response


class LogoutView(AuthBaseView):
    def post(self, request):
        _require_csrf_header(request)
        token = request.COOKIES.get(settings.REFRESH_COOKIE_NAME)
        if token:
            try:
                RefreshToken(token).blacklist()
            except TokenError:
                pass  # already invalid: nothing to revoke
        response = Response(status=status.HTTP_204_NO_CONTENT)
        _clear_refresh_cookie(response)
        return response


class MeView(generics.RetrieveUpdateAPIView):
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ['get', 'patch', 'head', 'options']

    def get_object(self):
        return self.request.user


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = request.user
        if not user.check_password(serializer.validated_data['current_password']):
            raise serializers.ValidationError({'current_password': ['Current password is incorrect.']})
        try:
            validate_password(serializer.validated_data['new_password'], user=user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({'new_password': list(exc.messages)})
        user.set_password(serializer.validated_data['new_password'])
        user.save()
        for outstanding in OutstandingToken.objects.filter(user=user):
            BlacklistedToken.objects.get_or_create(token=outstanding)  # sign out everywhere
        response = Response(status=status.HTTP_204_NO_CONTENT)
        _clear_refresh_cookie(response)
        return response
