from flask import Flask, redirect, render_template, url_for
from flask_migrate import Migrate
from extensions import db, login_manager
from flask_login import LoginManager, current_user, login_required


app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'

migrate = Migrate(app, db)


db.init_app(app)
login_manager.login_view = 'auth.login'
login_manager.init_app(app)

from models import User
from auth import auth_bp
from routes.employee import employee_bp
from routes.employer import employer_bp

app.register_blueprint(auth_bp)
app.register_blueprint(employee_bp)
app.register_blueprint(employer_bp)

@app.route('/')
def home():
    return redirect(url_for('auth.login'))

@app.route('/dashboard')
@login_required
def dashboard():
    return render_template("dashboard.html")

if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)
