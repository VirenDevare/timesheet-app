from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from models import db, User, Timesheet
from datetime import datetime

employer_bp = Blueprint('employer', __name__)

@employer_bp.route('/employer-dashboard')
@login_required
def employer_dashboard():
    # Only allow employer role
    if current_user.role != 'employer':
        return "Access denied", 403

    selected_user = request.args.get('username', '')
    selected_week = request.args.get('week', '')

    # Get all usernames for filter dropdown
    user_list = [u[0] for u in db.session.query(User.username).order_by(User.username).all()]

    # Query all timesheets joined with users (SHOW ALL STATUSES)
    query = db.session.query(Timesheet, User).join(User)
    if selected_user:
        query = query.filter(User.username == selected_user)
    timesheets = query.order_by(Timesheet.week_start.desc().nullslast(), Timesheet.clock_in.asc()).all()

    # Group by (username, week_start) and calculate weekly totals
    grouped = {}
    week_set = set()
    weekly_totals = {}

    for ts, user in timesheets:
        wk_start = ts.week_start or (ts.clock_in.date() if ts.clock_in else None)
        key = (user.username, wk_start)
        if key not in grouped:
            grouped[key] = []
        grouped[key].append((ts, user))
        if wk_start:
            week_set.add(wk_start)

        if key not in weekly_totals:
            weekly_totals[key] = {'total_hours': 0, 'overtime_hours': 0}

        weekly_totals[key]['total_hours'] += ts.total_hours or 0
        weekly_totals[key]['overtime_hours'] += ts.overtime_hours or 0

    # Convert week_set dates to strings YYYY-MM-DD for the template
    week_list = sorted([w.strftime('%Y-%m-%d') for w in week_set], reverse=True)

    if selected_week:
        try:
            filter_week = datetime.strptime(selected_week, "%Y-%m-%d").date()
            grouped = {k: v for k, v in grouped.items() if k[1] == filter_week}
            weekly_totals = {k: v for k, v in weekly_totals.items() if k[1] == filter_week}
        except Exception:
            pass

    return render_template(
        "employer_dashboard.html",
        user_list=user_list,
        selected_user=selected_user,
        grouped=grouped,
        week_list=week_list,
        selected_week=selected_week,
        weekly_totals=weekly_totals
    )

@employer_bp.route('/approve-entry/<int:entry_id>', methods=['POST'])
@login_required
def approve_entry(entry_id):
    if current_user.role != 'employer':
        return "Access denied", 403
    ts = Timesheet.query.get_or_404(entry_id)
    ts.status = "approved"
    ts.reviewer_comment = request.form.get('reviewer_comment', '')
    db.session.commit()
    flash(f"Approved timesheet for {ts.clock_in.strftime('%Y-%m-%d')} ({ts.user_id})", "success")
    return redirect(url_for('employer.employer_dashboard'))

@employer_bp.route('/reject-entry/<int:entry_id>', methods=['POST'])
@login_required
def reject_entry(entry_id):
    if current_user.role != 'employer':
        return "Access denied", 403
    ts = Timesheet.query.get_or_404(entry_id)
    ts.status = "rejected"
    ts.reviewer_comment = request.form.get('reviewer_comment', '')
    db.session.commit()
    flash(f"Rejected timesheet for {ts.clock_in.strftime('%Y-%m-%d')} ({ts.user_id})", "danger")
    return redirect(url_for('employer.employer_dashboard'))
