import pytest
from django.contrib.auth import get_user_model


@pytest.mark.django_db
def test_create_user_normalises_email_and_hashes_password():
    User = get_user_model()
    user = User.objects.create_user(
        email='Test@Example.COM', password='a-long-password-123', display_name='Tester'
    )
    assert user.email == 'test@example.com'
    assert user.password != 'a-long-password-123'
    assert user.check_password('a-long-password-123')


@pytest.mark.django_db
def test_email_must_be_unique():
    User = get_user_model()
    User.objects.create_user(email='a@example.com', password='a-long-password-123')
    with pytest.raises(Exception):
        User.objects.create_user(email='A@example.com', password='another-long-pass-1')
