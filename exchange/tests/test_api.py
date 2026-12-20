"""API tests: the whole flow through HTTP, plus the privacy rules."""
from django.test import override_settings
from rest_framework.test import APIClient, APITestCase

NAMES = ["asha", "ben", "chen", "dev", "esha"]  # asha is the organizer


# Fast password hashing: tests only.
@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class ApiTests(APITestCase):
    def register(self, name):
        c = APIClient()
        r = c.post("/api/auth/register",
                   {"email": f"{name}@example.com", "password": "pine-cone-42!", "name": name.title()},
                   format="json")
        self.assertEqual(r.status_code, 201, r.data)
        c.credentials(HTTP_AUTHORIZATION="Token " + r.data["token"])
        return c

    def setUp(self):
        """Asha creates a group; the others join and fill in a wishlist."""
        self.c = {"asha": self.register("asha")}
        group = self.c["asha"].post("/api/groups", {"name": "Friends", "budget_amount": "500.00"},
                                    format="json").data
        self.url = f"/api/groups/{group['id']}"
        self.invite = f"/api/groups/join/{group['invite_token']}"
        for name in NAMES[1:]:
            self.c[name] = self.register(name)
            self.assertEqual(self.c[name].post(self.invite).status_code, 200)
        for name in NAMES:
            self.c[name].put(f"{self.url}/me",
                             {"wishlist": f"{name} wants socks", "address": f"{name} street"},
                             format="json")

    def member_id(self, name):
        rows = self.c["asha"].get(f"{self.url}/members").data
        return next(r["id"] for r in rows if r["name"] == name.title())

    def receivers(self, names):
        """{giver name: receiver name} read the only allowed way: each person's own view."""
        out = {}
        for name in names:
            r = self.c[name].get(f"{self.url}/my-assignment")
            self.assertEqual(r.status_code, 200, r.data)
            out[name] = r.data["name"].lower()
        return out

    def assert_valid_draw(self, names):
        got = self.receivers(names)
        self.assertEqual(sorted(got.values()), sorted(names))  # everyone receives once
        self.assertTrue(all(g != r for g, r in got.items()))  # nobody draws themselves
        return got

    # --- auth ---

    def test_login_is_case_insensitive_and_api_needs_a_token(self):
        self.assertEqual(APIClient().get("/api/groups").status_code, 401)
        r = APIClient().post("/api/auth/login", {"email": "ASHA@example.com", "password": "pine-cone-42!"},
                             format="json")
        self.assertEqual(r.status_code, 200)
        self.assertIn("token", r.data)

    # --- privacy ---

    def test_outsider_sees_nothing(self):
        zed = self.register("zed")
        for path in ["", "/members", "/me", "/my-assignment"]:
            self.assertEqual(zed.get(self.url + path).status_code, 404, path)

    def test_members_list_shows_names_only(self):
        rows = self.c["ben"].get(f"{self.url}/members").data
        self.assertEqual(len(rows), 5)
        self.assertEqual(set(rows[0]), {"id", "name"})

    def test_no_assignment_before_draw(self):
        self.assertEqual(self.c["ben"].get(f"{self.url}/my-assignment").status_code, 404)

    def test_only_organizer_can_draw_edit_or_exclude(self):
        ben = self.c["ben"]
        self.assertEqual(ben.post(f"{self.url}/draw").status_code, 403)
        self.assertEqual(ben.patch(self.url, {"budget_amount": "1"}, format="json").status_code, 403)
        self.assertEqual(ben.get(f"{self.url}/exclusions").status_code, 403)

    # --- draw ---

    def test_draw_gives_everyone_someone_else_with_their_wishlist(self):
        self.assertEqual(self.c["asha"].post(f"{self.url}/draw").status_code, 200)
        got = self.assert_valid_draw(NAMES)
        r = self.c["ben"].get(f"{self.url}/my-assignment").data
        self.assertEqual(r["wishlist"], f"{got['ben']} wants socks")
        self.assertEqual(r["address"], f"{got['ben']} street")

    def test_exclusions_are_respected(self):
        asha = self.c["asha"]
        pair = {"a": self.member_id("asha"), "b": self.member_id("ben")}
        self.assertEqual(asha.post(f"{self.url}/exclusions", pair, format="json").status_code, 200)
        self.assertEqual(len(asha.get(f"{self.url}/exclusions").data), 1)  # listed once
        asha.post(f"{self.url}/draw")
        got = self.assert_valid_draw(NAMES)
        self.assertNotEqual(got["asha"], "ben")
        self.assertNotEqual(got["ben"], "asha")

    def test_remove_exclusion(self):
        asha = self.c["asha"]
        a, b = self.member_id("asha"), self.member_id("ben")
        asha.post(f"{self.url}/exclusions", {"a": a, "b": b}, format="json")
        self.assertEqual(asha.delete(f"{self.url}/exclusions?a={a}&b={b}").data, [])

    def test_impossible_draw_names_the_person(self):
        asha = self.c["asha"]
        for name in NAMES[1:]:  # asha may give to nobody
            asha.post(f"{self.url}/exclusions", {"a": self.member_id("asha"), "b": self.member_id(name)},
                      format="json")
        r = asha.post(f"{self.url}/draw")
        self.assertEqual(r.status_code, 409)
        self.assertIn("Asha", r.data["detail"])

    def test_no_join_or_second_draw_after_draw(self):
        self.c["asha"].post(f"{self.url}/draw")
        self.assertEqual(self.register("zed").post(self.invite).status_code, 409)
        self.assertEqual(self.c["asha"].post(f"{self.url}/draw").status_code, 409)

    # --- leaving ---

    def test_leave_before_draw(self):
        r = self.c["chen"].post(f"{self.url}/members/{self.member_id('chen')}/remove")
        self.assertEqual(r.status_code, 204)
        self.assertEqual(len(self.c["asha"].get(f"{self.url}/members").data), 4)

    def test_dropout_after_draw_keeps_a_valid_draw(self):
        self.c["asha"].post(f"{self.url}/draw")
        dev_id = self.member_id("dev")
        self.assertEqual(self.c["dev"].post(f"{self.url}/members/{dev_id}/remove").status_code, 204)
        self.assertEqual(self.c["dev"].get(self.url).status_code, 404)  # dev is out
        self.assert_valid_draw([n for n in NAMES if n != "dev"])

    def test_who_can_remove_whom(self):
        chen_id = self.member_id("chen")
        self.assertEqual(self.c["ben"].post(f"{self.url}/members/{chen_id}/remove").status_code, 403)
        asha_id = self.member_id("asha")
        self.assertEqual(self.c["asha"].post(f"{self.url}/members/{asha_id}/remove").status_code, 409)
        self.assertEqual(self.c["asha"].post(f"{self.url}/members/{chen_id}/remove").status_code, 204)
