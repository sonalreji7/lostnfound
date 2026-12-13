import re

from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import Item

MAX_IMAGE_BYTES = int(3.5 * 1024 * 1024)  # Stay safely under Vercel's 4.5 MB request limit.
PHONE_RE = re.compile(r"^[0-9+\-\s()]{7,15}$")


class BaseItemForm(forms.ModelForm):
    """Shared validation and widgets for visitor item reports and staff edits."""

    class Meta:
        model = Item
        fields = ["name", "description", "image", "seen_at", "location", "mobile_number"]
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "Black wallet", "maxlength": "100"}),
            "description": forms.Textarea(
                attrs={"rows": 3, "placeholder": "Colour, brand, distinctive marks"}
            ),
            "image": forms.ClearableFileInput(attrs={"accept": "image/*"}),
            "seen_at": forms.DateInput(attrs={"type": "date"}),
            "location": forms.TextInput(attrs={"placeholder": "Near Stall 12", "maxlength": "200"}),
            "mobile_number": forms.TextInput(
                attrs={"type": "tel", "inputmode": "tel", "maxlength": "15", "placeholder": "Optional"}
            ),
        }

    def clean_name(self):
        name = (self.cleaned_data.get("name") or "").strip()
        if len(name) < 2:
            raise ValidationError("Please enter at least 2 characters for the item name.")
        return name

    def clean_description(self):
        description = (self.cleaned_data.get("description") or "").strip()
        if len(description) < 5:
            raise ValidationError("Please add a brief description so the item can be identified.")
        return description

    def clean_location(self):
        location = (self.cleaned_data.get("location") or "").strip()
        if not location:
            raise ValidationError("Please share where it was lost or found.")
        return location

    def clean_seen_at(self):
        seen_at = self.cleaned_data.get("seen_at")
        if seen_at and seen_at > timezone.localdate():
            raise ValidationError("Date cannot be in the future.")
        return seen_at

    def clean_mobile_number(self):
        mobile = (self.cleaned_data.get("mobile_number") or "").strip()
        if not mobile:
            return ""
        if not PHONE_RE.match(mobile) or sum(ch.isdigit() for ch in mobile) < 7:
            raise ValidationError("Enter a valid phone number (7–15 digits) or leave this blank.")
        return mobile

    def clean_image(self):
        image = self.cleaned_data.get("image")
        if image and getattr(image, "size", 0) > MAX_IMAGE_BYTES:
            raise ValidationError(
                "Photo must be 3.5 MB or smaller. Try choosing a smaller photo."
            )
        return image


class LostItemForm(BaseItemForm):
    """Visitor form for reporting a lost item (photo optional)."""

    class Meta(BaseItemForm.Meta):
        fields = ["name", "description", "image", "seen_at", "location", "mobile_number"]
        labels = {
            "name": "Item name",
            "description": "Description",
            "image": "Photo (optional)",
            "seen_at": "Date lost",
            "location": "Where did you lose it?",
            "mobile_number": "Mobile number (optional, shown to others)",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["image"].required = False
        self.fields["seen_at"].required = True
        self.fields["location"].required = True


class FoundItemForm(BaseItemForm):
    """Visitor form for reporting a found item (photo and current status required)."""

    class Meta(BaseItemForm.Meta):
        fields = ["name", "description", "image", "seen_at", "location", "status", "mobile_number"]
        labels = {
            "name": "Item name",
            "description": "Description",
            "image": "Photo",
            "seen_at": "Date found",
            "location": "Where did you find it?",
            "status": "Where is it now?",
            "mobile_number": "Mobile number (optional, shown to others)",
        }
        widgets = {
            **BaseItemForm.Meta.widgets,
            "description": forms.Textarea(
                attrs={
                    "rows": 3,
                    "placeholder": "Colour and type. Keep one detail secret to verify the owner.",
                }
            ),
            "status": forms.Select(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["image"].required = True
        self.fields["seen_at"].required = True
        self.fields["location"].required = True
        self.fields["status"].required = True
        self.fields["status"].choices = [("", "Choose one")] + list(Item.Status)


class ItemEditForm(BaseItemForm):
    """Staff-only form for editing an existing item."""

    class Meta(BaseItemForm.Meta):
        fields = [
            "item_type",
            "name",
            "description",
            "image",
            "seen_at",
            "location",
            "status",
            "mobile_number",
            "returned",
        ]
        labels = {
            "item_type": "Type",
            "name": "Item name",
            "description": "Description",
            "image": "Photo",
            "seen_at": "Date lost/found",
            "location": "Location",
            "status": "Current status (found items)",
            "mobile_number": "Mobile number",
            "returned": "Marked as returned",
        }
        widgets = {
            **BaseItemForm.Meta.widgets,
            "item_type": forms.Select(),
            "status": forms.Select(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["image"].required = False
        self.fields["status"].choices = [("", "—")] + list(Item.Status)
