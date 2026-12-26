from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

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



class RoomOwnershipWebsiteTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="maitri",
            password="Maitri-Password-482!",
        )
        self.participant = User.objects.create_user(
            username="rahul",
            password="Rahul-Password-591!",
        )
        self.room = Room.objects.create(
            name="Flask",
            description="Flask discussions",
            host=self.owner,
        )
        self.room.participants.add(self.owner, self.participant)
        self.message = Message.objects.create(
            user=self.participant,
            rooms=self.room,
            body="A participant can still discuss.",
        )

    def test_owner_and_participant_can_view_room_and_messages(self):
        detail_url = reverse("room-detail", args=(self.room.pk,))
        for user in (self.owner, self.participant):
            with self.subTest(user=user.username):
                self.client.force_login(user)
                response = self.client.get(detail_url)
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, self.room.name)
                self.assertContains(response, self.message.body)

    def test_owner_can_edit_without_changing_participants_or_messages(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse("update-room", args=(self.room.pk,)),
            {"name": "Flask Community", "description": "Updated description"},
        )
        self.assertRedirects(response, reverse("room-list"))
        self.room.refresh_from_db()
        self.assertEqual(self.room.name, "Flask Community")
        self.assertEqual(self.room.description, "Updated description")
        self.assertSetEqual(
            set(self.room.participants.values_list("pk", flat=True)),
            {self.owner.pk, self.participant.pk},
        )
        self.assertTrue(Message.objects.filter(pk=self.message.pk).exists())

    def test_participant_cannot_edit_or_delete_owner_room(self):
        self.client.force_login(self.participant)
        for route_name in ("update-room", "delete-room"):
            with self.subTest(route=route_name):
                response = self.client.post(
                    reverse(route_name, args=(self.room.pk,)),
                    {"name": "Unauthorized", "description": "Unauthorized"},
                )
                self.assertEqual(response.status_code, 404)

        self.room.refresh_from_db()
        self.assertEqual(self.room.name, "Flask")
        self.assertTrue(Room.objects.filter(pk=self.room.pk).exists())
        self.assertTrue(Message.objects.filter(pk=self.message.pk).exists())

    def test_anonymous_user_cannot_edit_or_delete_room(self):
        for route_name in ("update-room", "delete-room"):
            with self.subTest(route=route_name):
                response = self.client.get(reverse(route_name, args=(self.room.pk,)))
                self.assertRedirects(
                    response,
                    f"{reverse('login')}?next={reverse(route_name, args=(self.room.pk,))}",
                    fetch_redirect_response=False,
                )

                response = self.client.post(
                    reverse(route_name, args=(self.room.pk,)),
                    {"name": "Anonymous", "description": "Anonymous"},
                )
                self.assertEqual(response.status_code, 302)

        self.assertTrue(Room.objects.filter(pk=self.room.pk).exists())

    def test_get_delete_displays_confirmation_without_deleting_room(self):
        self.client.force_login(self.owner)
        response = self.client.get(reverse("delete-room", args=(self.room.pk,)))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(Room.objects.filter(pk=self.room.pk).exists())

    def test_owner_delete_removes_only_selected_room(self):
        other_room = Room.objects.create(name="Keep this room", host=self.owner)
        self.client.force_login(self.owner)
        response = self.client.post(reverse("delete-room", args=(self.room.pk,)))
        self.assertRedirects(response, reverse("room-list"))
        self.assertFalse(Room.objects.filter(pk=self.room.pk).exists())
        self.assertTrue(Room.objects.filter(pk=other_room.pk).exists())

    def test_edit_and_delete_controls_are_only_rendered_for_the_owner(self):
        detail_url = reverse("room-detail", args=(self.room.pk,))
        list_url = reverse("room-list")
        edit_url = reverse("update-room", args=(self.room.pk,))
        delete_url = reverse("delete-room", args=(self.room.pk,))
        for user, should_see_controls in (
            (self.owner, True),
            (self.participant, False),
        ):
            with self.subTest(user=user.username):
                self.client.force_login(user)
                detail_response = self.client.get(detail_url)
                self.assertEqual(detail_response.status_code, 200)
                self.assertEqual(
                    edit_url.encode() in detail_response.content,
                    should_see_controls,
                )
                self.assertEqual(
                    delete_url.encode() in detail_response.content,
                    should_see_controls,
                )

                list_response = self.client.get(list_url)
                self.assertEqual(list_response.status_code, 200)
                self.assertEqual(
                    edit_url.encode() in list_response.content,
                    should_see_controls,
                )
                self.assertEqual(
                    delete_url.encode() in list_response.content,
                    should_see_controls,
                )

                edit_response = self.client.get(edit_url)
                if should_see_controls:
                    self.assertEqual(edit_response.status_code, 200)
                    self.assertContains(edit_response, delete_url)
                else:
                    self.assertEqual(edit_response.status_code, 404)

    def test_fresh_csrf_tokens_work_after_login_for_create_edit_and_delete(self):
        csrf_client = Client(enforce_csrf_checks=True)
        login_url = reverse("login")
        response = csrf_client.get(login_url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        login_token = response.context["csrf_token"]
        response = csrf_client.post(
            login_url,
            {
                "username": self.owner.username,
                "password": "Maitri-Password-482!",
                "csrfmiddlewaretoken": login_token,
            },
        )
        self.assertEqual(response.status_code, 302)

        create_url = reverse("create-room")
        stale_token_response = csrf_client.post(
            create_url,
            {
                "name": "Stale-token room",
                "description": "A pre-login token must not be accepted",
                "csrfmiddlewaretoken": login_token,
            },
        )
        self.assertEqual(stale_token_response.status_code, 403)
        self.assertFalse(Room.objects.filter(name="Stale-token room").exists())

        response = csrf_client.get(create_url)
        create_token = response.context["csrf_token"]
        response = csrf_client.post(
            create_url,
            {
                "name": "CSRF-created",
                "description": "Created with the rendered form token",
                "csrfmiddlewaretoken": create_token,
            },
        )
        self.assertEqual(response.status_code, 302)
        created_room = Room.objects.get(name="CSRF-created", host=self.owner)

        edit_url = reverse("update-room", args=(created_room.pk,))
        response = csrf_client.get(edit_url)
        edit_token = response.context["csrf_token"]
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        response = csrf_client.post(
            edit_url,
            {
                "name": "CSRF-edited",
                "description": "Edited with the rendered form token",
                "csrfmiddlewaretoken": edit_token,
            },
        )
        self.assertEqual(response.status_code, 302)
        created_room.refresh_from_db()
        self.assertEqual(created_room.name, "CSRF-edited")

        delete_url = reverse("delete-room", args=(created_room.pk,))
        response = csrf_client.get(delete_url)
        delete_token = response.context["csrf_token"]
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        response = csrf_client.post(
            delete_url,
            {"csrfmiddlewaretoken": delete_token},
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Room.objects.filter(pk=created_room.pk).exists())


class RoomOwnershipAPITests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="api-maitri",
            password="Maitri-API-Password-482!",
        )
        self.participant = User.objects.create_user(
            username="api-rahul",
            password="Rahul-API-Password-591!",
        )
        self.room = Room.objects.create(
            name="Flask",
            description="Flask API discussion",
            host=self.owner,
        )
        self.room.participants.add(self.participant)
        self.list_url = reverse("room-list-api", kwargs={"version": "v1"})
        self.detail_url = reverse(
            "room-detail-api",
            kwargs={"version": "v1", "pk": self.room.pk},
        )

    def test_anonymous_user_can_read_rooms_but_cannot_create(self):
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json()["results"][0]["host"], self.owner.pk)

        response = self.client.post(
            self.list_url,
            {"name": "Anonymous API room", "description": "No host"},
            content_type="application/json",
        )
        self.assertIn(
            response.status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )

    def test_authenticated_user_creates_room_as_host_even_if_host_is_submitted(self):
        api_client = APIClient()
        api_client.force_authenticate(user=self.participant)
        response = api_client.post(
            self.list_url,
            {
                "name": "Participant-created",
                "description": "The logged-in user owns this room",
                "host": self.owner.pk,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        created_room = Room.objects.get(name="Participant-created")
        self.assertEqual(created_room.host, self.participant)
        self.assertEqual(response.data["host"], self.participant.pk)

    def test_owner_can_put_patch_and_delete_room(self):
        api_client = APIClient()
        api_client.force_authenticate(user=self.owner)
        response = api_client.put(
            self.detail_url,
            {
                "name": "Flask PUT",
                "description": "Updated with PUT",
                "host": self.participant.pk,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.room.refresh_from_db()
        self.assertEqual(self.room.host, self.owner)
        self.assertEqual(self.room.name, "Flask PUT")

        response = api_client.patch(
            self.detail_url,
            {"description": "Updated with PATCH", "host": self.participant.pk},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.room.refresh_from_db()
        self.assertEqual(self.room.host, self.owner)
        self.assertEqual(self.room.description, "Updated with PATCH")

        response = api_client.delete(self.detail_url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Room.objects.filter(pk=self.room.pk).exists())

    def test_participant_cannot_put_patch_or_delete_owner_room(self):
        api_client = APIClient()
        api_client.force_authenticate(user=self.participant)
        requests = (
            (
                "PUT",
                lambda: api_client.put(
                    self.detail_url,
                    {"name": "Taken over", "description": "No"},
                    format="json",
                ),
            ),
            (
                "PATCH",
                lambda: api_client.patch(
                    self.detail_url,
                    {"name": "Taken over"},
                    format="json",
                ),
            ),
            ("DELETE", lambda: api_client.delete(self.detail_url)),
        )
        for method, send_request in requests:
            with self.subTest(method=method):
                response = send_request()
                self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        self.room.refresh_from_db()
        self.assertEqual(self.room.host, self.owner)
        self.assertEqual(self.room.name, "Flask")
        self.assertTrue(Room.objects.filter(pk=self.room.pk).exists())

    def test_missing_room_returns_404(self):
        missing_url = reverse(
            "room-detail-api",
            kwargs={"version": "v1", "pk": 999999},
        )
        api_client = APIClient()
        api_client.force_authenticate(user=self.owner)
        for method, send_request in (
            ("GET", lambda: self.client.get(missing_url)),
            ("PUT", lambda: api_client.put(
                missing_url,
                {"name": "Missing", "description": "Missing"},
                format="json",
            )),
            ("PATCH", lambda: api_client.patch(
                missing_url,
                {"name": "Missing"},
                format="json",
            )),
            ("DELETE", lambda: api_client.delete(missing_url)),
        ):
            with self.subTest(method=method):
                self.assertEqual(send_request().status_code, status.HTTP_404_NOT_FOUND)
