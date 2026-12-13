"""
URL configuration for lostnfound project.
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path

from Items import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path("", views.main_page, name="main_page"),
    path("lost/", views.lost_items, name="lost_items"),
    path("found/", views.found_items, name="found_items"),
    path("lost/list/", views.lost_items_list, name="lost_items_list"),
    path("found/list/", views.found_items_list, name="found_items_list"),
    path("search/", views.search_items, name="search_items"),
    path("items/<int:pk>/edit/", views.item_edit, name="item_edit"),
    path("items/<int:pk>/delete/", views.item_delete, name="item_delete"),
    path("items/<int:pk>/toggle-returned/", views.item_toggle_returned, name="item_toggle_returned"),
    path("blob/", views.blob_media, name="blob_media"),
]

if settings.DEBUG and not settings.USE_VERCEL_BLOB:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
