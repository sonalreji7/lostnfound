from urllib.parse import urlparse

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_POST
from vercel.blob import sync as blob

from .forms import FoundItemForm, ItemEditForm, LostItemForm
from .models import Item

ITEMS_PER_PAGE = 12


def _paginate(request, queryset, per_page=ITEMS_PER_PAGE):
    paginator = Paginator(queryset, per_page)
    return paginator.get_page(request.GET.get("page"))


def _safe_next_url(request, fallback_name, *fallback_args):
    candidate = request.POST.get("next") or request.GET.get("next") or ""
    if candidate and url_has_allowed_host_and_scheme(
        candidate, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return candidate
    return reverse(fallback_name, args=fallback_args)


def _handle_report(request, form_class, item_type, template_name, redirect_name):
    if request.method == "POST":
        form = form_class(request.POST, request.FILES)
        if form.is_valid():
            item = form.save(commit=False)
            item.item_type = item_type
            item.save()
            label = "Lost" if item_type == "lost" else "Found"
            messages.success(request, f"{label} item “{item.name}” has been posted.")
            return redirect(redirect_name)
        messages.error(request, "Please check the highlighted fields and try again.")
    else:
        form = form_class()
    return render(request, template_name, {"form": form})


def main_page(request):
    active_items = Item.objects.filter(returned=False)
    context = {
        "lost_count": active_items.filter(item_type="lost").count(),
        "found_count": active_items.filter(item_type="found").count(),
    }
    return render(request, "Items/index.html", context)


def lost_items(request):
    return _handle_report(
        request,
        LostItemForm,
        "lost",
        "Items/report_lost.html",
        "lost_items_list",
    )


def found_items(request):
    return _handle_report(
        request,
        FoundItemForm,
        "found",
        "Items/report_found.html",
        "found_items_list",
    )


def lost_items_list(request):
    queryset = Item.objects.filter(item_type="lost", returned=False).order_by("-id")
    page_obj = _paginate(request, queryset)
    return render(
        request,
        "Items/lost_items_list.html",
        {"lost_items": page_obj, "page_obj": page_obj},
    )


def found_items_list(request):
    queryset = Item.objects.filter(item_type="found", returned=False).order_by("-id")
    page_obj = _paginate(request, queryset)
    return render(
        request,
        "Items/found_items_list.html",
        {"found_items": page_obj, "page_obj": page_obj},
    )


def search_items(request):
    q = request.GET.get("q", "").strip()
    raw_type = (request.GET.get("type") or request.GET.get("item_type") or "all").strip().lower()
    item_type = raw_type if raw_type in ("lost", "found") else "all"

    has_filter = bool(q or item_type in ("lost", "found"))
    queryset = Item.objects.none()

    if has_filter:
        queryset = Item.objects.filter(returned=False)
        if item_type in ("lost", "found"):
            queryset = queryset.filter(item_type=item_type)
        if q:
            queryset = queryset.filter(
                Q(name__icontains=q) | Q(description__icontains=q) | Q(location__icontains=q)
            )
        queryset = queryset.order_by("-id")

    page_obj = _paginate(request, queryset)
    return render(
        request,
        "Items/search.html",
        {
            "items": page_obj,
            "page_obj": page_obj,
            "q": q,
            "item_type": item_type,
            "has_filter": has_filter,
        },
    )


@staff_member_required
def item_edit(request, pk):
    item = get_object_or_404(Item, pk=pk)
    default_list = "lost_items_list" if item.item_type == "lost" else "found_items_list"
    next_url = _safe_next_url(request, default_list)

    if request.method == "POST":
        old_image_name = item.image.name if item.image else ""
        form = ItemEditForm(request.POST, request.FILES, instance=item)
        if form.is_valid():
            updated = form.save()
            # Clean up replaced or cleared image file so storage stays tidy.
            new_image_name = updated.image.name if updated.image else ""
            if old_image_name and old_image_name != new_image_name:
                item.image.storage.delete(old_image_name)
            messages.success(request, f"Updated “{updated.name}”.")
            return redirect(next_url)
        messages.error(request, "Please fix the errors below.")
    else:
        form = ItemEditForm(instance=item)

    return render(
        request,
        "Items/item_edit.html",
        {"form": form, "item": item, "next_url": next_url},
    )


@staff_member_required
def item_delete(request, pk):
    item = get_object_or_404(Item, pk=pk)
    default_list = "lost_items_list" if item.item_type == "lost" else "found_items_list"
    next_url = _safe_next_url(request, default_list)

    if request.method == "POST":
        name = item.name
        if item.image:
            item.image.delete(save=False)
        item.delete()
        messages.success(request, f"Deleted “{name}”.")
        return redirect(next_url)

    return render(
        request,
        "Items/item_confirm_delete.html",
        {"item": item, "next_url": next_url},
    )


@staff_member_required
@require_POST
def item_toggle_returned(request, pk):
    item = get_object_or_404(Item, pk=pk)
    item.returned = not item.returned
    item.save(update_fields=["returned"])
    state = "returned" if item.returned else "active"
    messages.success(request, f"Marked “{item.name}” as {state}.")
    default_list = "lost_items_list" if item.item_type == "lost" else "found_items_list"
    return redirect(_safe_next_url(request, default_list))


@require_GET
def blob_media(request):
    """Stream private Vercel Blob item photos safely for public board display."""
    target = request.GET.get("url", "").strip()
    parsed = urlparse(target)
    if (
        parsed.scheme != "https"
        or not parsed.netloc.endswith(".blob.vercel-storage.com")
        or not Item.objects.filter(image=target).exists()
    ):
        raise Http404("Image not found")

    access = "private" if ".private.blob." in parsed.netloc else "public"
    try:
        result = blob.get_blob(target, access=access)
    except blob.BlobNotFoundError as exc:
        raise Http404("Image not found") from exc

    response = HttpResponse(
        result.body,
        content_type=result.metadata.content_type or "image/jpeg",
    )
    response["Cache-Control"] = "public, max-age=86400"
    return response
