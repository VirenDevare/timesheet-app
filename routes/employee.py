from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from models import db, Timesheet
from datetime import datetime, date, timedelta

employee_bp = Blueprint('employee', __name__)

def get_week_start(dt):
    if isinstance(dt, datetime):
        dt = dt.date()
    return dt - timedelta(days=dt.weekday())

@employee_bp.route('/manual-timesheet', methods=['GET', 'POST'])
@login_required
def manual_timesheet():
    days_of_week = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
    error = None
    warning = None

    if request.method == 'POST':
        week_entries = []
        for day in days_of_week:
            date_str = request.form.get(f'{day.lower()}_date')
            clock_in_str = request.form.get(f'{day.lower()}_in')
            clock_out_str = request.form.get(f'{day.lower()}_out')
            break_hours = float(request.form.get(f'{day.lower()}_break', 0) or 0)

            if date_str and clock_in_str and clock_out_str:
                try:
                    clock_in_dt = datetime.strptime(date_str + ' ' + clock_in_str, '%Y-%m-%d %H:%M')
                    clock_out_dt = datetime.strptime(date_str + ' ' + clock_out_str, '%Y-%m-%d %H:%M')
                    if clock_out_dt <= clock_in_dt:
                        error = f"{day}: Clock-out must be after clock-in."
                        break

                    hours_worked = (clock_out_dt - clock_in_dt).total_seconds() / 3600
                    if hours_worked > 8 and break_hours < 1:
                        warning = f"{day}: You entered a break less than 1 hour for a {hours_worked:.2f}h shift. Please confirm this is correct."
                    week_entries.append((day, clock_in_dt, clock_out_dt, break_hours))
                except Exception:
                    error = f"{day}: Invalid date/time format."
                    break

        if not error and week_entries:
            user_entries = Timesheet.query.filter_by(user_id=current_user.id).all()
            for new_day, new_in, new_out, _ in week_entries:
                for ts in user_entries:
                    if ts.clock_in and ts.clock_out and ts.clock_in.date() == new_in.date():
                        if (new_in < ts.clock_out) and (ts.clock_in < new_out):
                            error = "Overlap with existing entry."
                            break
                if error:
                    break

        if not error and week_entries:
            for day, clock_in, clock_out, break_hours in week_entries:
                # MAIN FIX: Always use user-entered break_hours
                total_hours = round((clock_out - clock_in).total_seconds() / 3600 - float(break_hours), 2)
                overtime_hours = max(total_hours - 8, 0)
                is_overtime = overtime_hours > 0
                week_start = get_week_start(clock_in)
                new_entry = Timesheet(
                    user_id=current_user.id,
                    clock_in=clock_in,
                    clock_out=clock_out,
                    total_hours=total_hours,
                    break_hours=break_hours,
                    week_start=week_start,
                    overtime_hours=overtime_hours,
                    is_overtime=is_overtime,
                    status='pending'
                )
                db.session.add(new_entry)
            db.session.commit()
            if warning:
                flash(warning, "warning")
            flash("Manual timesheet submitted successfully!", "success")
            return redirect(url_for('employee.my_timesheet'))

        if error:
            flash(error, "error")
        elif not week_entries:
            flash("Please fill at least one day's entry.", "error")

    return render_template("manual_timesheet.html", days=days_of_week)

@employee_bp.route('/my-timesheet', methods=['GET'])
@login_required
def my_timesheet():
    period = request.args.get('period', 'all')
    now = datetime.now()
    q = Timesheet.query.filter_by(user_id=current_user.id)

    if period == 'week':
        start = now - timedelta(days=now.weekday())
        q = q.filter(Timesheet.clock_in >= start)
    elif period == 'month':
        start = now.replace(day=1)
        q = q.filter(Timesheet.clock_in >= start)

    entries = q.order_by(Timesheet.clock_in.desc()).all()
    total_hours = sum(float(entry.total_hours or 0) for entry in entries if entry.total_hours is not None)
    # Calculate weekly overtime
    weekly_overtime = 0
    if entries:
        week_start = get_week_start(entries[0].clock_in)
        week_entries = [e for e in entries if get_week_start(e.clock_in) == week_start]
        week_total = sum(e.total_hours for e in week_entries)
        weekly_overtime = max(0, week_total - 40)

    open_clockin = Timesheet.query.filter_by(
        user_id=current_user.id, clock_out=None
    ).order_by(Timesheet.clock_in.desc()).first()

    return render_template(
        "my_timesheet.html",
        entries=entries,
        total_hours=total_hours,
        period=period,
        open_clockin=open_clockin,
        now=datetime.now(),
        weekly_overtime=weekly_overtime
    )

@employee_bp.route('/clock-in', methods=['POST'])
@login_required
def clock_in():
    today = date.today()
    open_clockin = Timesheet.query.filter_by(user_id=current_user.id).filter(
        db.func.date(Timesheet.clock_in) == today,
        Timesheet.clock_out == None
    ).first()
    if open_clockin:
        flash("You already clocked in today.", "error")
        return redirect(url_for('employee.my_timesheet'))

    now = datetime.now()
    week_start = get_week_start(now)
    entry = Timesheet(
        user_id=current_user.id,
        clock_in=now,
        clock_out=None,
        total_hours=None,
        week_start=week_start,
        status='pending'
    )
    db.session.add(entry)
    db.session.commit()
    flash(f"Clocked in at {now.strftime('%I:%M %p')}", "success")
    return redirect(url_for('employee.my_timesheet'))

@employee_bp.route('/clock-out', methods=['POST'])
@login_required
def clock_out():
    today = date.today()
    entry = Timesheet.query.filter_by(user_id=current_user.id).filter(
        db.func.date(Timesheet.clock_in) == today,
        Timesheet.clock_out == None
    ).first()
    if not entry:
        flash("No active clock-in found for today.", "error")
        return redirect(url_for('employee.my_timesheet'))

    now = datetime.now()
    entry.clock_out = now
    # Optionally allow user to enter break on clock-out, here default to 1 if >8h
    worked_hours = (now - entry.clock_in).total_seconds() / 3600
    if worked_hours > 8 and (entry.break_hours is None or entry.break_hours == 0):
        break_hours = 1
    else:
        break_hours = entry.break_hours or 0
    entry.total_hours = round(worked_hours - break_hours, 2)
    # Overtime calculation
    entry.overtime_hours = max(entry.total_hours - 8, 0)
    entry.is_overtime = entry.overtime_hours > 0
    db.session.commit()
    flash(f"Clocked out at {now.strftime('%I:%M %p')}", "success")
    return redirect(url_for('employee.my_timesheet'))
