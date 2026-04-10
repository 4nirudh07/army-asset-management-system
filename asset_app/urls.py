from django.urls import path
from asset_app import views

urlpatterns = [
    # Auth
    path('', views.login_view, name='login'),
    path('login/', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('logout/', views.logout_view, name='logout'),

    # Dashboard (Using Django Class-Based Generic View)
    path('dashboard/', views.DashboardView.as_view(), name='dashboard'),

    # Asset CRUD
    path('assets/', views.AssetListView.as_view(), name='asset_list'),
    path('assets/add/', views.asset_add_view, name='asset_add'),
    path('assets/edit/<str:asset_id>/', views.asset_edit_view, name='asset_edit'),
    path('assets/delete/<str:asset_id>/', views.asset_delete_view, name='asset_delete'),

    # Simulation + API
    path('simulate/', views.simulate_view, name='simulate'),
    path('api/analytics/', views.api_analytics, name='api_analytics'),
]
