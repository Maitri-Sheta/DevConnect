from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .forms import RoomForm
from .models import Message, Room


class PublicPageTests(TestCase):
    def test_home_about_and_navigation_load(self):
        for route_name in ("home", "about", "room-list"):
            with self.subTest(route=route_name):
                response = self.client.get(reverse(route_name))
                self.assertEqual(response.status_code, 200)

        response = self.client.get(reverse("home"))
        self.assertContains(response, reverse("about"))
        self.assertContains(response, reverse("room-list"))
        self.assertContains(response, reverse("login"))
        self.assertContains(response, reverse("register"))


class RoomFunctionalityTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="room-owner",
            email="room-owner@example.com",
            password="Secure-Owner-Password-482!",
        )
        self.other_user = User.objects.create_user(
            username="other-user",
            password="Secure-Other-Password-591!",
        )
        self.client.force_login(self.owner)
        self.python_room = Room.objects.create(
            host=self.owner,
            name="Python Builders",
            description="Discuss Django and backend development",
        )
        self.design_room = Room.objects.create(
            host=self.other_user,
            name="Interface Workshop",
            description="Design systems and frontend craft",
        )
        self.legacy_room = Room.objects.create(
            host=None,
            name="Legacy Lounge",
            description="An older room without a host",
        )

    def test_room_list_and_search_by_name_and_description(self):
        response = self.client.get(reverse("room-list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.python_room.name)
        self.assertContains(response, self.design_room.name)
        self.assertContains(response, self.legacy_room.name)
        self.assertContains(response, "Hosted by")
        self.assertContains(response, self.owner.username)

        response = self.client.get(reverse("room-list"), {"q": "python"})
        self.assertContains(response, self.python_room.name)
        self.assertNotContains(response, self.design_room.name)

        response = self.client.get(reverse("room-list"), {"q": "BACKEND"})
        self.assertContains(response, self.python_room.name)
        self.assertNotContains(response, self.design_room.name)

    def test_empty_search_returns_all_rooms(self):
        response = self.client.get(reverse("room-list"), {"q": ""})
        for room in (self.python_room, self.design_room, self.legacy_room):
            with self.subTest(room=room.name):
                self.assertContains(response, room.name)

    def test_create_room_uses_current_user_and_ignores_host_input(self):
        response = self.client.post(
            reverse("create-room"),
            {
                "name": "New Community",
                "description": "A safe new room",
                "host": self.other_user.pk,
            },
        )
        self.assertRedirects(response, reverse("room-list"))
        room = Room.objects.get(name="New Community")
        self.assertEqual(room.host, self.owner)
        self.assertEqual(set(RoomForm().fields), {"name", "description"})

    def test_room_owner_can_edit_and_delete_with_post(self):
        response = self.client.post(
            reverse("update-room", args=(self.python_room.pk,)),
            {"name": "Python Builders Updated", "description": "Updated details"},
        )
        self.assertRedirects(response, reverse("room-list"))
        self.python_room.refresh_from_db()
        self.assertEqual(self.python_room.name, "Python Builders Updated")

        response = self.client.get(reverse("delete-room", args=(self.python_room.pk,)))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(Room.objects.filter(pk=self.python_room.pk).exists())
        response = self.client.post(reverse("delete-room", args=(self.python_room.pk,)))
        self.assertRedirects(response, reverse("room-list"))
        self.assertFalse(Room.objects.filter(pk=self.python_room.pk).exists())

    def test_user_cannot_edit_or_delete_another_users_room(self):
        for route_name in ("update-room", "delete-room"):
            with self.subTest(route=route_name):
                response = self.client.post(
                    reverse(route_name, args=(self.design_room.pk,)),
                    {"name": "Unauthorized change", "description": "No"},
                )
                self.assertEqual(response.status_code, 404)

        self.design_room.refresh_from_db()
        self.assertEqual(self.design_room.name, "Interface Workshop")

    def test_profile_shows_only_current_users_rooms_and_identity(self):
        response = self.client.get(reverse("profile"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.owner.username)
        self.assertContains(response, self.owner.email or "")
        self.assertContains(response, self.python_room.name)
        self.assertNotContains(response, self.design_room.name)
        self.assertNotContains(response, self.legacy_room.name)

    def test_room_list_displays_hostless_rooms_without_error(self):
        response = self.client.get(reverse("room-list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.legacy_room.name)
        self.assertContains(response, "Unknown")

    def test_join_and_leave_controls_follow_participant_membership(self):
        join_url = reverse("join-room", args=(self.python_room.pk,))
        leave_url = reverse("leave-room", args=(self.python_room.pk,))

        response = self.client.get(reverse("room-list"))
        self.assertContains(response, f'action="{join_url}"')
        self.assertNotContains(response, f'action="{leave_url}"')

        response = self.client.post(join_url)
        self.assertRedirects(response, reverse("room-list"))
        self.assertTrue(self.python_room.participants.filter(pk=self.owner.pk).exists())

        response = self.client.get(reverse("room-list"))
        self.assertContains(response, '<span class="participant-count">1</span>')
        self.assertContains(response, f'action="{leave_url}"')
        self.assertNotContains(response, f'action="{join_url}"')

        response = self.client.post(leave_url)
        self.assertRedirects(response, reverse("room-list"))
        self.assertFalse(self.python_room.participants.filter(pk=self.owner.pk).exists())

    def test_deleting_a_room_host_preserves_the_room_as_hostless(self):
        room = Room.objects.create(host=self.other_user, name="Keep This Room")
        self.other_user.delete()
        room.refresh_from_db()
        self.assertIsNone(room.host)

    def test_room_form_rejects_fields_not_in_model_form(self):
        form = RoomForm(
            data={
                "name": "Unexpected Field",
                "description": "",
                "host": self.other_user.pk,
            }
        )
        self.assertTrue(form.is_valid())
        self.assertNotIn("host", form.cleaned_data)


class RoomDetailTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="discussion-member",
            password="Secure-Discussion-Password-481!",
        )
        self.room = Room.objects.create(
            host=self.user,
            name="Django Discussions",
            description="A room for thoughtful Django conversations.",
        )

    def test_room_detail_shows_room_info_empty_state_and_login_prompt(self):
        response = self.client.get(reverse("room-detail", args=(self.room.pk,)))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.room.name)
        self.assertContains(response, self.room.description)
        self.assertContains(response, "No messages yet")
        self.assertContains(response, "Login")
        self.assertNotContains(response, "message-body")

    def test_signed_in_user_can_send_message_from_empty_room_detail(self):
        self.client.force_login(self.user)
        detail_url = reverse("room-detail", args=(self.room.pk,))
        response = self.client.get(detail_url)
        self.assertContains(response, 'id="message-body"')

        response = self.client.post(
            reverse("send-message", args=(self.room.pk,)),
            {"body": "Hello from the discussion room."},
        )
        self.assertRedirects(response, detail_url)
        message = Message.objects.get(rooms=self.room, user=self.user)
        self.assertEqual(message.body, "Hello from the discussion room.")

        response = self.client.get(detail_url)
        self.assertContains(response, message.body)
        self.assertContains(response, self.user.username)

    
    def test_message_owner_can_delete_their_own_message(self):
        message = Message.objects.create(
            user=self.user,
            rooms=self.room,
            body="My own message",
        )
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("delete-message", args=(message.pk,))
        )

        self.assertRedirects(
            response,
            reverse("room-detail", args=(self.room.pk,)),
        )
        self.assertFalse(Message.objects.filter(pk=message.pk).exists())

    def test_another_user_cannot_delete_someone_elses_message(self):
        another_user = User.objects.create_user(
            username="rahul",
            password="Secure-Rahul-Password-481!",
        )
        message = Message.objects.create(
            user=self.user,
            rooms=self.room,
            body="Maitri's message",
        )
        self.client.force_login(another_user)

        response = self.client.post(
            reverse("delete-message", args=(message.pk,))
        )

        self.assertTrue(Message.objects.filter(pk=message.pk).exists())
        self.assertEqual(response.status_code, 404)

    def test_delete_button_is_visible_only_to_message_owner(self):
        message = Message.objects.create(
            user=self.user,
            rooms=self.room,
            body="Ownership test message",
        )
        delete_url = reverse("delete-message", args=(message.pk,))

        # Message owner should see the delete button.
        self.client.force_login(self.user)
        response = self.client.get(
            reverse("room-detail", args=(self.room.pk,))
        )
        self.assertContains(response, delete_url)

        # Another user should not see the delete button.
        another_user = User.objects.create_user(
            username="rahul",
            password="Secure-Rahul-Password-481!",
        )
        self.client.force_login(another_user)
        response = self.client.get(
            reverse("room-detail", args=(self.room.pk,))
        )
        self.assertNotContains(response, delete_url)



class AuthenticationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="member",
            email="member@example.com",
            password="Valid-Member-Password-937!",
        )

    def test_registration_creates_user_and_duplicate_username_is_rejected(self):
        response = self.client.get(reverse("register"))
        self.assertEqual(response.status_code, 200)

        payload = {
            "username": "new-member",
            "password1": "Valid-New-Password-937!",
            "password2": "Valid-New-Password-937!",
        }
        response = self.client.post(reverse("register"), payload)
        self.assertRedirects(response, reverse("login"))
        self.assertTrue(User.objects.filter(username="new-member").exists())

        duplicate_payload = {
            "username": self.user.username,
            "password1": "Different-Password-937!",
            "password2": "Different-Password-937!",
        }
        response = self.client.post(reverse("register"), duplicate_payload)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "A user with that username already exists")

    def test_registration_enforces_password_validation(self):
        response = self.client.post(
            reverse("register"),
            {
                "username": "weak-password-user",
                "password1": "123",
                "password2": "123",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="weak-password-user").exists())

    def test_login_accepts_valid_credentials_and_rejects_invalid_credentials(self):
        response = self.client.get(reverse("login"))
        self.assertEqual(response.status_code, 200)

        response = self.client.post(
            reverse("login"),
            {"username": "member", "password": "Valid-Member-Password-937!"},
        )
        self.assertRedirects(response, reverse("home"))
        self.client.logout()

        response = self.client.post(
            reverse("login"),
            {"username": "member", "password": "wrong-password"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_ends_session(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse("logout"))
        self.assertRedirects(response, reverse("home"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_protected_views_redirect_anonymous_users_and_allow_members(self):
        owned_room = Room.objects.create(host=self.user, name="Member Room")
        protected_urls = (
            reverse("profile"),
            reverse("create-room"),
            reverse("update-room", args=(owned_room.pk,)),
            reverse("delete-room", args=(owned_room.pk,)),
        )
        for url in protected_urls:
            with self.subTest(url=url):
                self.client.logout()
                response = self.client.get(url)
                self.assertRedirects(
                    response,
                    f"{reverse('login')}?next={url}",
                    fetch_redirect_response=False,
                )

        self.client.force_login(self.user)
        for url in protected_urls:
            with self.subTest(authenticated_url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)

    def test_anonymous_post_cannot_create_edit_or_delete_rooms(self):
        room = Room.objects.create(name="Protected")
        self.client.logout()
        response = self.client.post(
            reverse("create-room"),
            {"name": "Anonymous", "description": ""},
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Room.objects.filter(name="Anonymous").exists())

        for route_name in ("update-room", "delete-room"):
            response = self.client.post(
                reverse(route_name, args=(room.pk,)),
                {"name": "Changed", "description": ""},
            )
            self.assertEqual(response.status_code, 302)
        self.assertTrue(Room.objects.filter(pk=room.pk).exists())

    def test_csrf_is_required_for_state_changing_auth_and_room_posts(self):
        from django.test import Client

        csrf_client = Client(enforce_csrf_checks=True)
        room = Room.objects.create(host=self.user, name="CSRF Protected")
        csrf_client.force_login(self.user)
        for route_name, kwargs in (
            ("create-room", {}),
            ("update-room", {"pk": room.pk}),
            ("delete-room", {"pk": room.pk}),
            ("logout", {}),
        ):
            with self.subTest(route=route_name):
                response = csrf_client.post(
                    reverse(route_name, kwargs=kwargs),
                    {"name": "Changed", "description": ""},
                )
                self.assertEqual(response.status_code, 403)

        response = csrf_client.post(
            reverse("register"),
            {
                "username": "csrf-user",
                "password1": "Valid-CSRF-Password-937!",
                "password2": "Valid-CSRF-Password-937!",
            },
        )
        self.assertEqual(response.status_code, 403)
        response = csrf_client.post(
            reverse("login"),
            {"username": "member", "password": "Valid-Member-Password-937!"},
        )
        self.assertEqual(response.status_code, 403)
