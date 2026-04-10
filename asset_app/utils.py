"""
utils.py — Analytics (Pandas) + Visualization (Matplotlib)
"""

import os
import io
import base64
import random
from datetime import datetime, timedelta

import pandas as pd
import matplotlib
matplotlib.use('Agg')   # headless backend
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import numpy as np
from django.conf import settings

from asset_app.mongo import get_db, get_activity_log

CHART_DIR = os.path.join(settings.BASE_DIR, 'static', 'charts')
os.makedirs(CHART_DIR, exist_ok=True)


# ── Load assets into DataFrame ────────────────────────────────────────────────

def _assets_df(filters=None):
    db = get_db()
    query = filters or {}
    records = list(db.assets.find(query, {'_id': 0}))
    if not records:
        return pd.DataFrame()
    df = pd.DataFrame(records)
    df['fuel_level'] = pd.to_numeric(df['fuel_level'], errors='coerce').fillna(0)
    df['latitude'] = pd.to_numeric(df['latitude'], errors='coerce')
    df['longitude'] = pd.to_numeric(df['longitude'], errors='coerce')
    if 'last_updated' in df.columns:
        df['last_updated'] = pd.to_datetime(df['last_updated'], errors='coerce')
    return df


# ── Analytics functions ───────────────────────────────────────────────────────

def get_analytics(filters=None):
    df = _assets_df(filters)
    if df.empty:
        return {
            'total': 0, 'active': 0, 'inactive': 0, 'maintenance': 0,
            'avg_fuel': 0, 'assets_by_type': {}, 'assets_by_status': {},
            'maintenance_frequency': 0, 'low_fuel_count': 0,
        }

    total = len(df)
    status_counts = df['status'].value_counts().to_dict() if 'status' in df.columns else {}
    active = status_counts.get('Active', 0)
    inactive = status_counts.get('Inactive', 0)
    maintenance = status_counts.get('Maintenance', 0)
    avg_fuel = float(np.mean(df['fuel_level'].values)) if not df['fuel_level'].empty else 0.0
    min_fuel = float(np.min(df['fuel_level'].values)) if not df['fuel_level'].empty else 0.0
    max_fuel = float(np.max(df['fuel_level'].values)) if not df['fuel_level'].empty else 0.0

    assets_by_type = df['type'].value_counts().to_dict() if 'type' in df.columns else {}
    low_fuel_count = int(np.sum(df['fuel_level'].values < 25))
    maintenance_frequency = maintenance  # count of assets currently in maintenance

    # Syllabus: Use a lambda function
    # Sort status counts by count descending using a lambda
    sorted_status = dict(sorted(status_counts.items(), key=lambda item: item[1], reverse=True))

    return {
        'total': total,
        'active': active,
        'inactive': inactive,
        'maintenance': maintenance,
        'avg_fuel': round(avg_fuel, 2),
        'min_fuel': round(min_fuel, 2),
        'max_fuel': round(max_fuel, 2),
        'assets_by_type': assets_by_type,
        'assets_by_status': sorted_status,
        'maintenance_frequency': maintenance_frequency,
        'low_fuel_count': low_fuel_count,
    }


def get_assets_per_type():
    df = _assets_df()
    if df.empty or 'type' not in df.columns:
        return {}
    return df['type'].value_counts().to_dict()


def get_most_used_asset_types():
    return get_assets_per_type()


def get_avg_fuel_by_type():
    df = _assets_df()
    if df.empty:
        return {}
    return df.groupby('type')['fuel_level'].mean().round(2).to_dict()


# ── Alert generation ──────────────────────────────────────────────────────────

BOUNDS = {'lat_min': 10.0, 'lat_max': 35.0, 'lon_min': 68.0, 'lon_max': 97.0}


def generate_alerts(filters=None):
    df = _assets_df(filters)
    alerts = []
    if df.empty:
        return alerts

    ts = datetime.utcnow()

    # Low fuel
    low_fuel = df[df['fuel_level'] < 25]
    for _, row in low_fuel.iterrows():
        alerts.append({
            'type': 'LOW_FUEL',
            'asset_id': row.get('asset_id', ''),
            'name': row.get('name', ''),
            'message': f"Low fuel ({row['fuel_level']:.1f}%) on asset {row.get('name', '')}",
            'severity': 'danger',
            'created_at': ts,
        })

    # Inactive assets
    if 'status' in df.columns:
        inactive = df[df['status'] == 'Inactive']
        for _, row in inactive.head(10).iterrows():
            alerts.append({
                'type': 'INACTIVE',
                'asset_id': row.get('asset_id', ''),
                'name': row.get('name', ''),
                'message': f"Asset {row.get('name', '')} is INACTIVE",
                'severity': 'warning',
                'created_at': ts,
            })

    # Out-of-bound
    if 'latitude' in df.columns and 'longitude' in df.columns:
        oob = df[
            (df['latitude'] < BOUNDS['lat_min']) | (df['latitude'] > BOUNDS['lat_max']) |
            (df['longitude'] < BOUNDS['lon_min']) | (df['longitude'] > BOUNDS['lon_max'])
        ]
        for _, row in oob.head(10).iterrows():
            alerts.append({
                'type': 'OUT_OF_BOUNDS',
                'asset_id': row.get('asset_id', ''),
                'name': row.get('name', ''),
                'message': f"Asset {row.get('name', '')} out of operational bounds "
                           f"(lat={row['latitude']:.2f}, lon={row['longitude']:.2f})",
                'severity': 'danger',
                'created_at': ts,
            })

    return alerts


# ── Chart helpers ─────────────────────────────────────────────────────────────

def _save_chart(fig, name: str) -> str:
    """Save figure and return static URL path with cache busting."""
    path = os.path.join(CHART_DIR, name)
    fig.savefig(path, dpi=100, bbox_inches='tight', facecolor='#0d1117')
    plt.close(fig)
    return f'/static/charts/{name}?v={random.randint(1000, 9999)}'


def _apply_military_style(ax, title='', xlabel='', ylabel=''):
    ax.set_facecolor('#161b22')
    ax.title.set_color('#c9d1d9')
    ax.xaxis.label.set_color('#8b949e')
    ax.yaxis.label.set_color('#8b949e')
    ax.tick_params(colors='#8b949e')
    for spine in ax.spines.values():
        spine.set_edgecolor('#30363d')
    if title:
        ax.set_title(title, color='#c9d1d9', fontsize=13, fontweight='bold', pad=12)
    if xlabel:
        ax.set_xlabel(xlabel, color='#8b949e')
    if ylabel:
        ax.set_ylabel(ylabel, color='#8b949e')
    ax.grid(axis='y', color='#30363d', linestyle='--', linewidth=0.5)


# 1. Bar chart — assets by type
def chart_assets_by_type(filters=None) -> str:
    df = _assets_df(filters)
    if df.empty or 'type' not in df.columns:
        return ''

    counts = df['type'].value_counts()
    colors = ['#388bfd', '#3fb950', '#f78166']

    fig, ax = plt.subplots(figsize=(7, 4), facecolor='#0d1117')
    bars = ax.bar(counts.index, counts.values, color=colors[:len(counts)], edgecolor='#30363d', linewidth=0.8)
    for bar, val in zip(bars, counts.values):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 1,
                str(val), ha='center', va='bottom', color='#c9d1d9', fontsize=10)
    _apply_military_style(ax, 'Assets by Type', 'Type', 'Count')
    return _save_chart(fig, 'chart_type.png')


# 2. Pie chart — asset status distribution
def chart_status_distribution(filters=None) -> str:
    df = _assets_df(filters)
    if df.empty or 'status' not in df.columns:
        return ''

    counts = df['status'].value_counts()
    colors = {'Active': '#3fb950', 'Maintenance': '#d29922', 'Inactive': '#f78166'}
    pie_colors = [colors.get(s, '#8b949e') for s in counts.index]

    fig, ax = plt.subplots(figsize=(6, 5), facecolor='#0d1117')
    wedges, texts, autotexts = ax.pie(
        counts.values, labels=counts.index, autopct='%1.1f%%',
        colors=pie_colors, startangle=140,
        wedgeprops={'edgecolor': '#0d1117', 'linewidth': 2},
        textprops={'color': '#c9d1d9'},
    )
    for at in autotexts:
        at.set_color('#0d1117')
        at.set_fontweight('bold')
    ax.set_facecolor('#161b22')
    ax.set_title('Asset Status Distribution', color='#c9d1d9', fontsize=13, fontweight='bold', pad=12)
    fig.patch.set_facecolor('#0d1117')
    return _save_chart(fig, 'chart_status.png')


# 3. Line chart — activity over time (using activity log or simulated)
def chart_activity_over_time(filters=None) -> str:
    db = get_db()
    
    # Apply filtering to activity_log by matching asset_ids if filters are present
    log_query = {}
    if filters:
        filtered_df = _assets_df(filters)
        if not filtered_df.empty and 'asset_id' in filtered_df.columns:
            asset_ids = filtered_df['asset_id'].tolist()
            log_query = {'asset_id': {'$in': asset_ids}}
        else:
            # If filters return no assets, mock an empty query
            log_query = {'asset_id': {'$in': []}}
            
    log = list(db.activity_log.find(log_query, {'timestamp': 1, '_id': 0}).sort('timestamp', 1).limit(500))

    if len(log) < 3:
        # Simulate activity points for visual demo
        base = datetime.utcnow() - timedelta(days=30)
        log = [{'timestamp': base + timedelta(hours=i * 4)} for i in range(60)]

    df = pd.DataFrame(log)
    df['timestamp'] = pd.to_datetime(df['timestamp'], errors='coerce')
    df = df.dropna(subset=['timestamp'])
    df['date'] = df['timestamp'].dt.date
    daily = df.groupby('date').size().reset_index(name='count')
    daily['date'] = pd.to_datetime(daily['date'])

    fig, ax = plt.subplots(figsize=(8, 4), facecolor='#0d1117')
    ax.plot(daily['date'], daily['count'], color='#388bfd', linewidth=2, marker='o',
            markersize=4, markerfacecolor='#58a6ff')
    ax.fill_between(daily['date'], daily['count'], alpha=0.2, color='#388bfd')
    _apply_military_style(ax, 'Asset Activity Over Time', 'Date', 'Events')
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %d'))
    plt.setp(ax.xaxis.get_majorticklabels(), rotation=30, ha='right', color='#8b949e')
    return _save_chart(fig, 'chart_activity.png')


# 4. Scatter plot — fuel level vs latitude
def chart_fuel_vs_location(filters=None) -> str:
    df = _assets_df(filters)
    if df.empty or 'latitude' not in df.columns:
        return ''

    df = df.dropna(subset=['latitude', 'fuel_level'])
    type_colors = {'Vehicle': '#388bfd', 'Weapon': '#f78166', 'Equipment': '#3fb950'}
    colors = df['type'].map(type_colors).fillna('#8b949e') if 'type' in df.columns else '#388bfd'

    fig, ax = plt.subplots(figsize=(8, 4), facecolor='#0d1117')
    scatter = ax.scatter(df['latitude'], df['fuel_level'], c=colors, alpha=0.6,
                         s=20, edgecolors='none')
    # Legend
    for label, color in type_colors.items():
        ax.scatter([], [], c=color, label=label, s=40)
    ax.legend(facecolor='#161b22', edgecolor='#30363d', labelcolor='#c9d1d9', fontsize=9)
    _apply_military_style(ax, 'Fuel Level vs Latitude', 'Latitude', 'Fuel Level (%)')
    return _save_chart(fig, 'chart_fuel_location.png')


# 5. Boxplot — Fuel distribution by Base Location
def chart_fuel_boxplot(filters=None) -> str:
    df = _assets_df(filters)
    if df.empty or 'base_location' not in df.columns:
        return ''

    # Get top 5 bases by asset count to avoid overcrowding the boxplot
    top_bases = df['base_location'].value_counts().nlargest(5).index
    df_filtered = df[df['base_location'].isin(top_bases)]
    
    data_to_plot = [df_filtered[df_filtered['base_location'] == base]['fuel_level'].dropna().values 
                    for base in top_bases]

    fig, ax = plt.subplots(figsize=(8, 4), facecolor='#0d1117')
    
    boxprops = dict(linestyle='-', linewidth=2, color='#388bfd')
    medianprops = dict(linestyle='-', linewidth=2, color='#f78166')
    whiskerprops = dict(linestyle='--', linewidth=1.5, color='#8b949e')
    capprops = dict(color='#8b949e', linewidth=1.5)
    flierprops = dict(marker='o', markerfacecolor='#d29922', markersize=6, linestyle='none')

    ax.boxplot(data_to_plot, patch_artist=True,
               boxprops=boxprops, medianprops=medianprops, 
               whiskerprops=whiskerprops, capprops=capprops, 
               flierprops=flierprops)
    
    # Fill boxes with semi-transparent color
    for patch in ax.patches:
        patch.set_facecolor((56/255, 139/255, 253/255, 0.2))
        
    ax.set_xticklabels(top_bases)
    _apply_military_style(ax, 'Fuel Distribution by Location', 'Base Location', 'Fuel Level (%)')
    plt.setp(ax.xaxis.get_majorticklabels(), rotation=20, ha='right', color='#8b949e', fontsize=9)
    
    return _save_chart(fig, 'chart_boxplot.png')


# 6. Bar chart — Monthly distribution
def chart_monthly_distribution(filters=None) -> str:
    df = _assets_df(filters)
    if df.empty or 'last_updated' not in df.columns:
        return ''
    
    # Extract month
    df['month'] = df['last_updated'].dt.month_name()
    # Ensure correct month ordering
    month_order = [
        'January', 'February', 'March', 'April', 'May', 'June',
        'July', 'August', 'September', 'October', 'November', 'December'
    ]
    counts = df['month'].value_counts().reindex(month_order).fillna(0)
    
    fig, ax = plt.subplots(figsize=(8, 4), facecolor='#0d1117')
    bars = ax.bar(counts.index, counts.values, color='#388bfd', edgecolor='#30363d', linewidth=0.8)
    
    # Add labels on top of bars
    for bar in bars:
        height = bar.get_height()
        if height > 0:
            ax.text(bar.get_x() + bar.get_width()/2., height + 0.5,
                    f'{int(height)}', ha='center', va='bottom', color='#c9d1d9', fontsize=9)

    _apply_military_style(ax, 'Monthly Activity Distribution', 'Month', 'Asset Count')
    plt.setp(ax.xaxis.get_majorticklabels(), rotation=30, ha='right', color='#8b949e', fontsize=9)
    
    return _save_chart(fig, 'chart_monthly.png')


# ── Generate all charts ───────────────────────────────────────────────────────

def generate_all_charts(filters=None) -> dict:
    return {
        'chart_type': chart_assets_by_type(filters),
        'chart_status': chart_status_distribution(filters),
        'chart_activity': chart_activity_over_time(filters),
        'chart_fuel': chart_fuel_vs_location(filters),
        'chart_boxplot': chart_fuel_boxplot(filters),
        'chart_monthly': chart_monthly_distribution(filters),
    }
