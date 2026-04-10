"""
views.py — All view logic for Army Asset Monitoring System
"""

import math
from datetime import datetime

from django.shortcuts import render, redirect
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.views.generic import TemplateView, View
from django.utils.decorators import method_decorator
import re

from asset_app import mongo, utils


# ── Auth decorator ────────────────────────────────────────────────────────────

def login_required(view_func):
    def wrapper(request, *args, **kwargs):
        if not request.session.get('user_email'):
            messages.warning(request, 'Please log in to access this page.')
            return redirect('login')
        return view_func(request, *args, **kwargs)
    wrapper.__name__ = view_func.__name__
    return wrapper


# ── Auth views ────────────────────────────────────────────────────────────────

def login_view(request):
    if request.session.get('user_email'):
        return redirect('dashboard')
    if request.method == 'POST':
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')
        if not email or not password:
            messages.error(request, 'Email and password are required.')
            return render(request, 'login.html')
        user = mongo.authenticate_user(email, password)
        if user:
            request.session['user_email'] = user['email']
            request.session['user_name'] = user['name']
            messages.success(request, f"Welcome back, {user['name']}!")
            return redirect('dashboard')
        else:
            messages.error(request, 'Invalid email or password.')
    return render(request, 'login.html')


def register_view(request):
    if request.session.get('user_email'):
        return redirect('dashboard')
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')
        confirm = request.POST.get('confirm_password', '')
        # Validation
        errors = []
        if not name:
            errors.append('Full name is required.')
        if not email or '@' not in email:
            errors.append('Valid email is required.')
        if len(password) < 6:
            errors.append('Password must be at least 6 characters.')
        if password != confirm:
            errors.append('Passwords do not match.')
        if errors:
            for e in errors:
                messages.error(request, e)
            return render(request, 'register.html')
        ok, msg = mongo.register_user(name, email, password)
        if ok:
            messages.success(request, msg + ' Please log in.')
            return redirect('login')
        else:
            messages.error(request, msg)
    return render(request, 'register.html')


def logout_view(request):
    request.session.flush()
    messages.info(request, 'You have been logged out.')
    return redirect('login')


# ── Dashboard ─────────────────────────────────────────────────────────────────

# ── Dashboard (Class-Based Generic View) ──────────────────────────────────────

@method_decorator(login_required, name='dispatch')
class DashboardView(TemplateView):
    template_name = 'dashboard.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        request = self.request

        search = request.GET.get('search', '').strip()
        status_filter = request.GET.get('status', '')
        type_filter = request.GET.get('type', '')
        year_filter = request.GET.get('year', '')

        filters = {}
        if search:
            filters['$or'] = [
                {'asset_id': {'$regex': search, '$options': 'i'}},
                {'name': {'$regex': search, '$options': 'i'}},
            ]
        if status_filter:
            filters['status'] = status_filter
        if type_filter:
            filters['type'] = type_filter

        if year_filter and year_filter.isdigit():
            y = int(year_filter)
            filters['last_updated'] = {
                '$gte': datetime(y, 1, 1),
                '$lt': datetime(y + 1, 1, 1)
            }

        try:
            analytics = utils.get_analytics(filters)
            charts = utils.generate_all_charts(filters)
            alerts = utils.generate_alerts(filters)
            mongo.save_alerts(alerts)
        except Exception as e:
            messages.error(request, f'Dashboard error: {e}')
            analytics = {}
            charts = {}
            alerts = []

        context.update({
            'analytics': analytics,
            'charts': charts,
            'alerts': alerts[:20],
            'search': search,
            'status_filter': status_filter,
            'type_filter': type_filter,
            'year_filter': year_filter,
            'years': mongo.get_distinct_years(),
            'user_name': request.session.get('user_name', 'Operator'),
            'now': datetime.utcnow(),
        })
        return context


# ── Asset List ────────────────────────────────────────────────────────────────

# ── Asset List (Class-Based Generic View) ─────────────────────────────────────

@method_decorator(login_required, name='dispatch')
class AssetListView(View):
    def get(self, request):
        page = int(request.GET.get('page', 1))
        per_page = 20
        search = request.GET.get('search', '').strip()
        status_filter = request.GET.get('status', '')
        type_filter = request.GET.get('type', '')
        year_filter = request.GET.get('year', '')

        filters = {}
        if search:
            filters['$or'] = [
                {'asset_id': {'$regex': search, '$options': 'i'}},
                {'name': {'$regex': search, '$options': 'i'}},
            ]
        if status_filter:
            filters['status'] = status_filter
        if type_filter:
            filters['type'] = type_filter

        if year_filter and year_filter.isdigit():
            y = int(year_filter)
            filters['last_updated'] = {
                '$gte': datetime(y, 1, 1),
                '$lt': datetime(y + 1, 1, 1)
            }

        assets, total = mongo.get_all_assets(filters=filters, page=page, per_page=per_page)
        total_pages = math.ceil(total / per_page) if total else 1
        page_range = list(range(1, total_pages + 1))

        try:
            analytics = utils.get_analytics(filters)
            charts = utils.generate_all_charts(filters)
        except Exception as e:
            analytics = {}
            charts = {}

        context = {
            'assets': assets,
            'total': total,
            'page': page,
            'per_page': per_page,
            'total_pages': total_pages,
            'page_range': page_range,
            'search': search,
            'status_filter': status_filter,
            'type_filter': type_filter,
            'year_filter': year_filter,
            'years': mongo.get_distinct_years(),
            'analytics': analytics,
            'charts': charts,
            'user_name': request.session.get('user_name', 'Operator'),
        }
        return render(request, 'assets/list.html', context)


# ── Add Asset ─────────────────────────────────────────────────────────────────

@login_required
def asset_add_view(request):
    messages.error(request, 'Adding new assets is currently restricted.')
    return redirect('dashboard')


# ── Edit Asset ────────────────────────────────────────────────────────────────

@login_required
def asset_edit_view(request, asset_id):
    messages.error(request, 'Editing assets is currently restricted.')
    return redirect('dashboard')


# ── Delete Asset ───────────────────────────────────────────────────────────────

@login_required
def asset_delete_view(request, asset_id):
    messages.error(request, 'Deleting assets is currently restricted.')
    return redirect('dashboard')


# ── Simulate GPS ──────────────────────────────────────────────────────────────

@login_required
def simulate_view(request):
    """Trigger one round of GPS simulation via AJAX or form POST."""
    try:
        from asset_app.simulate import run_simulation
        updated, alerts = run_simulation()
        messages.success(request, f'Simulation complete: {updated} assets updated, {len(alerts)} new alerts.')
    except Exception as e:
        messages.error(request, f'Simulation error: {e}')
    return redirect('dashboard')


# ── API: asset count by type (JSON) ──────────────────────────────────────────

@login_required
def api_analytics(request):
    data = utils.get_analytics()
    return JsonResponse(data)


# ── Form parsing helper ───────────────────────────────────────────────────────

def _parse_asset_form(post, editing=False):
    errors = []
    asset_id = post.get('asset_id', '').strip()
    name = post.get('name', '').strip()
    asset_type = post.get('type', '').strip()
    status = post.get('status', '').strip()
    base_location = post.get('base_location', '').strip()
    maintenance_priority = post.get('maintenance_priority', '').strip()

    if not editing:
        if not asset_id:
            errors.append('Asset ID is required.')
        elif not re.match(r'^[A-Z0-9]{3}-\d{4}$', asset_id):
            errors.append('Asset ID must match syllabus regex pattern (e.g. VEH-0042 / ABC-1234).')
            
    if not name:
        errors.append('Asset name is required.')
    if asset_type not in ('Vehicle', 'Weapon', 'Equipment'):
        errors.append('Type must be Vehicle, Weapon, or Equipment.')
    if status not in ('Active', 'Maintenance', 'Inactive'):
        errors.append('Status must be Active, Maintenance, or Inactive.')
    if not base_location:
        errors.append('Base location is required.')
    if maintenance_priority not in ('Low', 'Medium', 'High'):
        errors.append('Maintenance priority must be Low, Medium, or High.')

    try:
        lat = float(post.get('latitude', 0))
    except ValueError:
        lat = 0.0
        errors.append('Latitude must be a number.')
    try:
        lon = float(post.get('longitude', 0))
    except ValueError:
        lon = 0.0
        errors.append('Longitude must be a number.')
    try:
        fuel = float(post.get('fuel_level', 0))
        if not (0 <= fuel <= 100):
            errors.append('Fuel level must be between 0 and 100.')
    except ValueError:
        fuel = 0.0
        errors.append('Fuel level must be a number.')

    data = {
        'asset_id': asset_id,
        'name': name,
        'type': asset_type,
        'status': status,
        'latitude': lat,
        'longitude': lon,
        'fuel_level': fuel,
        'base_location': base_location,
        'maintenance_priority': maintenance_priority,
    }
    return data, errors
