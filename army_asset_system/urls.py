from django.urls import path, include

urlpatterns = [
    path('', include('asset_app.urls')),
]
