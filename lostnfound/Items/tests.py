import io
import tempfile
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image
from vercel.blob import BlobError

from .forms import MAX_IMAGE_BYTES
from .models import Item
from .storage import VercelBlobStorage


def make_test_image(name="photo.jpg", size=(64, 64), fmt="JPEG"):
    buf = io.BytesIO()
    Image.new("RGB", size, color=(29, 78, 216)).save(buf, format=fmt)
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/jpeg")


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class LostAndFoundViewsTests(TestCase):
    def setUp(self):
        self.today = timezone.localdate()
        self.user_model = get_user_model()
        self.staff = self.user_model.objects.create_user(
            username="deskadmin", password="secret-password-123", is_staff=True
        )

    def test_visitor_pages_load_without_login(self):
        for name in ("main_page", "lost_items", "found_items", "lost_items_list", "found_items_list", "search_items"):
            resp = self.client.get(reverse(name))
            self.assertEqual(resp.status_code, 200, f"{name} did not return 200")

    def test_report_lost_item_optional_photo(self):
        resp = self.client.post(
            reverse("lost_items"),
            {
                "name": "Blue bottle",
                "description": "Metal insulated bottle with stickers",
                "seen_at": self.today.isoformat(),
                "location": "Hall B",
                "mobile_number": "9876543210",
            },
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        item = Item.objects.get(name="Blue bottle")
        self.assertEqual(item.item_type, "lost")
        self.assertEqual(item.seen_at, self.today)
        self.assertContains(resp, "Blue bottle")

    def test_report_lost_rejects_future_date_and_oversized_image(self):
        tomorrow = (self.today + timedelta(days=1)).isoformat()
        big_file = SimpleUploadedFile(
            "huge.jpg", b"x" * (MAX_IMAGE_BYTES + 10), content_type="image/jpeg"
        )
        resp = self.client.post(
            reverse("lost_items"),
            {
                "name": "Watch",
                "description": "Silver watch near booth 4",
                "seen_at": tomorrow,
                "location": "Booth 4",
                "image": big_file,
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(Item.objects.count(), 0)
        self.assertContains(resp, "Date cannot be in the future.")

    def test_report_found_requires_photo_and_valid_status(self):
        resp = self.client.post(
            reverse("found_items"),
            {
                "name": "Keychain",
                "description": "Three brass keys on blue lanyard",
                "seen_at": self.today.isoformat(),
                "location": "Entrance",
                "status": "handed",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(Item.objects.count(), 0)

        resp_ok = self.client.post(
            reverse("found_items"),
            {
                "name": "Keychain",
                "description": "Three brass keys on blue lanyard",
                "seen_at": self.today.isoformat(),
                "location": "Entrance",
                "status": "handed",
                "image": make_test_image(),
            },
            follow=True,
        )
        self.assertEqual(resp_ok.status_code, 200)
        item = Item.objects.get(name="Keychain")
        self.assertEqual(item.item_type, "found")
        self.assertEqual(item.status, "handed")
        self.assertTrue(bool(item.image.name))

    def test_search_filters_by_query_and_type_and_hides_returned(self):
        Item.objects.create(
            item_type="lost", name="Leather wallet", description="Brown", location="Cafe"
        )
        Item.objects.create(
            item_type="found", name="Canvas wallet", description="Blue", location="Cafe"
        )
        Item.objects.create(
            item_type="found",
            name="Returned wallet",
            description="Black",
            location="Cafe",
            returned=True,
        )

        resp_all = self.client.get(reverse("search_items"), {"q": "wallet", "type": "all"})
        self.assertContains(resp_all, "Leather wallet")
        self.assertContains(resp_all, "Canvas wallet")
        self.assertNotContains(resp_all, "Returned wallet")

        resp_found = self.client.get(reverse("search_items"), {"q": "wallet", "type": "found"})
        self.assertNotContains(resp_found, "Leather wallet")
        self.assertContains(resp_found, "Canvas wallet")

        resp_type_only = self.client.get(reverse("search_items"), {"type": "lost"})
        self.assertContains(resp_type_only, "Leather wallet")
        self.assertNotContains(resp_type_only, "Canvas wallet")

    def test_pagination_on_lists_and_search(self):
        for i in range(15):
            Item.objects.create(
                item_type="lost",
                name=f"Item {i:02d}",
                description="Exhibition item",
                location="Main Hall",
            )

        page1 = self.client.get(reverse("lost_items_list"))
        page2 = self.client.get(reverse("lost_items_list"), {"page": 2})
        self.assertEqual(len(page1.context["page_obj"]), 12)
        self.assertEqual(len(page2.context["page_obj"]), 3)

        search_p2 = self.client.get(
            reverse("search_items"), {"q": "Exhibition", "type": "lost", "page": 2}
        )
        self.assertEqual(len(search_p2.context["page_obj"]), 3)

    def test_admin_only_actions_require_staff(self):
        item = Item.objects.create(
            item_type="lost",
            name="Umbrella",
            description="Compact navy umbrella",
            location="Gate 2",
        )

        # Visitors do not see admin controls and cannot invoke admin routes.
        list_resp = self.client.get(reverse("lost_items_list"))
        self.assertNotContains(list_resp, "Mark returned")

        for url in (
            reverse("item_edit", args=[item.pk]),
            reverse("item_delete", args=[item.pk]),
        ):
            self.assertEqual(self.client.get(url).status_code, 302)
        self.assertEqual(
            self.client.post(reverse("item_toggle_returned", args=[item.pk])).status_code, 302
        )

        # Staff user can edit, toggle returned, and delete.
        self.client.force_login(self.staff)
        list_staff_resp = self.client.get(reverse("lost_items_list"))
        self.assertContains(list_staff_resp, "Mark returned")

        edit_resp = self.client.post(
            reverse("item_edit", args=[item.pk]),
            {
                "item_type": "lost",
                "name": "Navy Umbrella",
                "description": "Compact navy umbrella with wooden handle",
                "seen_at": self.today.isoformat(),
                "location": "Gate 2",
            },
            follow=True,
        )
        self.assertEqual(edit_resp.status_code, 200)
        item.refresh_from_db()
        self.assertEqual(item.name, "Navy Umbrella")

        self.client.post(reverse("item_toggle_returned", args=[item.pk]))
        item.refresh_from_db()
        self.assertTrue(item.returned)

        self.client.post(reverse("item_delete", args=[item.pk]))
        self.assertFalse(Item.objects.filter(pk=item.pk).exists())


class VercelBlobStorageTests(TestCase):
    @patch("Items.storage.blob.delete_blob")
    @patch("Items.storage.blob.put_blob")
    def test_blob_storage_saves_and_deletes_via_sync_sdk(self, mock_put, mock_delete):
        mock_put.return_value = SimpleNamespace(
            url="https://example.public.blob.vercel-storage.com/items/test-abc123.jpg"
        )
        storage = VercelBlobStorage(access="public")
        img = make_test_image("test.jpg")

        saved_name = storage._save("items/test.jpg", img)
        self.assertEqual(
            saved_name,
            "https://example.public.blob.vercel-storage.com/items/test-abc123.jpg",
        )
        self.assertEqual(storage.url(saved_name), saved_name)
        mock_put.assert_called_once()
        _, kwargs = mock_put.call_args
        self.assertEqual(kwargs["access"], "public")
        self.assertTrue(kwargs["add_random_suffix"])

        storage.delete(saved_name)
        mock_delete.assert_called_once_with(saved_name)

    @patch("Items.storage.blob.put_blob")
    def test_blob_storage_falls_back_to_private_store(self, mock_put):
        private_url = "https://store123.private.blob.vercel-storage.com/items/test-xyz.jpg"
        mock_put.side_effect = [
            BlobError("Vercel Blob: Cannot use public access on a private store."),
            SimpleNamespace(url=private_url),
        ]
        storage = VercelBlobStorage(access="public")
        saved_name = storage._save("items/test.jpg", make_test_image("test.jpg"))
        self.assertEqual(saved_name, private_url)
        self.assertEqual(storage.access, "private")
        self.assertTrue(storage.url(saved_name).startswith("/blob/?url="))

    @patch("Items.views.blob.get_blob")
    def test_blob_media_proxy_streams_item_image_and_blocks_unknown(self, mock_get):
        private_url = "https://store123.private.blob.vercel-storage.com/items/test-xyz.jpg"
        Item.objects.create(
            item_type="lost",
            name="Backpack",
            description="Blue backpack",
            location="Lobby",
            image=private_url,
        )
        mock_get.return_value = SimpleNamespace(
            body=b"fake-jpeg-bytes",
            metadata=SimpleNamespace(content_type="image/jpeg"),
        )

        ok = self.client.get(reverse("blob_media"), {"url": private_url})
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.content, b"fake-jpeg-bytes")
        self.assertEqual(ok["Content-Type"], "image/jpeg")

        bad = self.client.get(reverse("blob_media"), {"url": "https://evil.example.com/x.jpg"})
        self.assertEqual(bad.status_code, 404)

        unlinked = self.client.get(
            reverse("blob_media"),
            {"url": "https://store123.private.blob.vercel-storage.com/items/other.jpg"},
        )
        self.assertEqual(unlinked.status_code, 404)
