import os
from functools import wraps

from flask import Flask, render_template, redirect, url_for, request, flash
from flask_login import (LoginManager, login_user, login_required,
                         logout_user, current_user)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

from forms import RegisterForm, LoginForm, ProfileForm
from models import db, User, Student

app = Flask(__name__, instance_relative_config=True)
os.makedirs(app.instance_path, exist_ok=True)

# ---------- Configuration ----------
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'my-secret-key')
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get(
    'DATABASE_URL', 'sqlite:///' + os.path.join(app.instance_path, 'app.db'))
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['MAX_CONTENT_LENGTH'] = 2 * 1024 * 1024          # 2 MB upload limit

UPLOAD_FOLDER = os.path.join(app.static_folder, 'uploads')   # static/uploads
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
ALLOWED_EXTENSIONS = {'jpg', 'jpeg', 'png'}
ALLOWED_MIMETYPES = {'image/jpeg', 'image/png'}

db.init_app(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


# ---------- Exercise 1: role-based access decorator ----------
def admin_required(view):
    """Allow only logged-in users whose role is 'admin'."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated:
            return login_manager.unauthorized()
        if current_user.role != 'admin':
            flash("Permission denied: only admins can do that.")
            return redirect(url_for('students'))
        return view(*args, **kwargs)
    return wrapped


# ---------- Public pages ----------
@app.route('/')
def home():
    return render_template('home.html')


@app.route('/about')
def about():
    return render_template('about.html')


@app.route('/contact')
def contact():
    return render_template('contact.html')


# ---------- Authentication ----------
@app.route('/register', methods=['GET', 'POST'])
def register():
    form = RegisterForm()
    if form.validate_on_submit():
        if User.query.filter_by(email=form.email.data).first():
            flash("Email already registered.")
            return redirect(url_for('register'))
        # Everyone who self-registers is a 'viewer'; admins are assigned in the database.
        user = User(email=form.email.data,
                    password=generate_password_hash(form.password.data),
                    role='viewer')
        db.session.add(user)
        db.session.commit()
        flash("Registration successful!")
        return redirect(url_for('login'))
    return render_template('register.html', form=form)


@app.route('/login', methods=['GET', 'POST'])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        if user and check_password_hash(user.password, form.password.data):
            login_user(user)
            flash(f"Logged in successfully as {user.role}.")
            return redirect(url_for('students'))
        flash("Invalid email or password.")
    return render_template('login.html', form=form)


@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash("You have been logged out.")
    return redirect(url_for('home'))


# ---------- Exercise 1: students (view = everyone, add/delete = admin) ----------
@app.route('/students')
@login_required
def students():
    student_list = Student.query.order_by(Student.full_name).all()
    return render_template('students.html', students=student_list)


@app.route('/add-student', methods=['POST'])
@admin_required
def add_student():
    name = request.form['name'].strip()
    email = request.form['email'].strip()
    if Student.query.filter_by(email=email).first():
        flash("A student with that email already exists.")
    else:
        db.session.add(Student(full_name=name, email=email))
        db.session.commit()
        flash(f"Student '{name}' added.")
    return redirect(url_for('students'))


@app.route('/delete-student/<int:id>', methods=['POST'])
@admin_required
def delete_student(id):
    student = Student.query.get_or_404(id)
    db.session.delete(student)
    db.session.commit()
    flash("Student deleted.")
    return redirect(url_for('students'))


# ---------- Exercise 2: profile management with image upload ----------
def allowed_image(file):
    ext = file.filename.rsplit('.', 1)[-1].lower() if '.' in file.filename else ''
    return ext in ALLOWED_EXTENSIONS and file.mimetype in ALLOWED_MIMETYPES


@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    # Only current_user is ever edited, so users cannot change anyone else's profile.
    form = ProfileForm(display_name=current_user.display_name)
    if form.validate_on_submit():
        file = form.picture.data
        if file and file.filename:
            if not allowed_image(file):
                flash("Invalid file. Only .jpg, .jpeg and .png images are allowed.")
                return redirect(url_for('profile'))
            safe_name = secure_filename(file.filename)
            filename = f"user_{current_user.id}_{safe_name}"
            file.save(os.path.join(UPLOAD_FOLDER, filename))
            old = current_user.image_filename
            if old and old != filename:
                old_path = os.path.join(UPLOAD_FOLDER, old)
                if os.path.exists(old_path):
                    os.remove(old_path)
            current_user.image_filename = filename
        current_user.display_name = form.display_name.data.strip()
        db.session.commit()
        flash("Profile updated successfully.")
        return redirect(url_for('profile'))
    return render_template('profile.html', form=form, user=current_user)


@app.errorhandler(413)
def file_too_large(e):
    flash("File too large (2 MB maximum).")
    return redirect(url_for('profile'))


# ---------- Run ----------
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        # Seed one admin account (change this password!)
        if not User.query.filter_by(email='admin@tup.edu.ph').first():
            db.session.add(User(email='admin@tup.edu.ph',
                                password=generate_password_hash('admin123'),
                                role='admin', display_name='Administrator'))
            db.session.commit()
    app.run(debug=True)
